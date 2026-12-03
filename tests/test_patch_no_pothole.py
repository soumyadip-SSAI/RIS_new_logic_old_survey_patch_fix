"""PATCH (patch_fix_no_pothole): a survey without any master_pothole file runs, and its Pothole rows in ris_view_data
are written with total_defects_ca / affected_length_ca_m / _km empty instead of 0."""
import pandas as pd

from ris_kpi import config
from ris_kpi.common.silver import load_silver
from ris_kpi.common.storage import as_text
from ris_kpi.ris_view.view_table import build_view

from test_new_logic import rows

UPC = pd.DataFrame({"upc": ["N/1"], "upc_length_km": [1.0], "upc_lane_length_km": [4.0]})
M10 = rows(lane=["L1"], start_chainage=[0.0], end_chainage=[10.0], length_m=[10.0], pavement_type=["Asphalt"],
           roughness_final_flag=[1], roughness_status=["Open"], rutting_final_flag=[0], rutting_status=["Open"],
           cracking_final_flag=[1], cracking_status=["Open"], final_flag=[1], total_status=["Open"])


def tables(pothole):
    status = lambda **c: rows(**c)
    return {
        "Roughness": status(id=["a"], breach_flag=["1"], final_status=["Open"], pavement_type=["Asphalt"]),
        "Rutting": status(id=["a"], breach_flag=["0"], final_status=["Open"], pavement_type=["Asphalt"]),
        "Cracking": status(id=["a", "b"], breach_flag=["1", "1"], final_status=["Open", "Open"],
                           pavement_type=["Cement Concrete", "Asphalt"]),
        "Pothole": pothole,
        "Ravelling": status(id=["a"], breach_flag=["0"], final_status=["Open"], pavement_type=["Asphalt"]),
    }


def test_pothole_without_silver_rows_is_written_empty():
    empty = rows(id=[], breach_flag=[], final_status=[], pavement_type=[])
    view = build_view(tables(empty), M10, UPC, blank_defects=["Pothole"])
    pothole = view[view.defect_type == "Pothole"]
    # one row per pavement group of the survey's Cracking rows, open and close
    assert sorted(zip(pothole.pavement_type, pothole.status)) == [
        ("Asphalt", "close"), ("Asphalt", "open"), ("Cement Concrete", "close"), ("Cement Concrete", "open")]
    assert pothole[["total_defects_ca", "affected_length_ca_m", "affected_length_ca_km"]].isna().all().all()
    total = view[(view.defect_type == "Total") & (view.status == "open")].iloc[0]
    assert total.total_defects_ca == 3                                  # roughness 1 + cracking 2, pothole not counted
    other = view[view.defect_type != "Pothole"]
    assert other["total_defects_ca"].notna().all() and other["affected_length_ca_m"].notna().all()
    # in the CSV: empty cells, the other counts stay whole numbers
    text = as_text(view, empty_as_null=False)
    assert (text.loc[text.defect_type == "Pothole", "total_defects_ca"] == "").all()
    assert set(text.loc[text.defect_type == "Cracking", "total_defects_ca"]) == {"0", "1"}   # not "1.0"


def test_survey_with_potholes_is_unchanged():
    pothole = rows(id=["p"], breach_flag=["1"], final_status=["Closed"], pavement_type=["Asphalt"])
    view = build_view(tables(pothole), M10, UPC, blank_defects=[])
    pothole_rows = view[view.defect_type == "Pothole"]
    assert pothole_rows["total_defects_ca"].tolist() == [0, 1]           # Asphalt open 0, close 1
    assert (pothole_rows["affected_length_ca_m"] == 0).all()


def test_missing_master_pothole_file_is_read_as_empty(tmp_path, monkeypatch):
    monkeypatch.setattr(config, "SILVER_SCOPE", [{"Zone": "A", "Phase": "1", "Cycle": "1", "UPC": "N/08078/01001/PB"}])
    assert config.POTHOLE_TABLE in config.OPTIONAL_SILVER_TABLES
    out = load_silver(tmp_path, config.POTHOLE_TABLE)
    assert out.empty and {"id", "upc", "breach_flag", "pavement_type"} <= set(out.columns)
    assert config.RisView.BLANK_WHEN_NO_SILVER_ROWS == ["Pothole"]
