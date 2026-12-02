"""Published rejection-family contract, parameters and raw-patient separation."""
from tools.check_api_contract import create_contract_app


def test_rejection_swagger_groups_provenance_and_existing_parameters():
    app = create_contract_app()
    spec = app.test_client().get("/apispec_1.json").get_json()
    for area in ("facilities", "laboratories"):
        operation = spec["paths"]["/hiv/ad/cd4/" + area + "/rejection_reasons/"]["get"]
        assert operation["responses"]["200"]["schema"]["$ref"] == "#/definitions/AdCd4RejectionReasons"
        assert "RegisteredDateTime" in operation["description"]
        assert len(operation["parameters"]) == (5 if area == "laboratories" else 4)
    properties = spec["definitions"]["AdCd4RejectionReasons"]["items"]["properties"]
    assert {"rejection_group", "source_reasons", "total"} <= properties.keys()
    assert "unknown" in properties["rejection_group"]["enum"]
    assert properties["source_reasons"]["items"]["properties"]["total"]["minimum"] == 1
    # Patient results still expose their original reason fields.
    patient = spec["definitions"]["AdCd4Patient"]["properties"]
    assert "rejection_code" in patient and "rejection_group" not in patient
