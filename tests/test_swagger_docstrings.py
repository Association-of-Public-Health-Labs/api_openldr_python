"""The Swagger spec must build.

One invalid endpoint docstring makes /apispec_1.json return 500, which breaks
the whole Swagger UI (/apidocs/). An unquoted ": " inside a description is the
usual cause.
"""
from tools.check_api_contract import create_contract_app, check_contract


def test_swagger_spec_builds():
    app = create_contract_app()
    assert check_contract(app)["ok"]

    response = app.test_client().get("/apispec_1.json")

    assert response.status_code == 200
    paths = response.get_json()["paths"]
    assert "/hiv/vl/laboratories/rejected_samples/" in paths
    assert "/hiv/vl/summary/samples_history/" in paths
    assert "/usage/events" in paths
    for path in ("/usage/summary/", "/usage/active_users_by_month/", "/usage/by_dashboard/", "/usage/top_users/",
                 "/usage/top_pages/", "/usage/patient_access/", "/admin/audit"):
        assert path in paths
