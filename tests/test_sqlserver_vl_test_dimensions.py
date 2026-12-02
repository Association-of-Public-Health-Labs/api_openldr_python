"""Real VL grouped report SQL on the explicit disposable SQL Server 2014 target."""
from datetime import datetime
import pytest
from db.database import db
from auth.user_model import User
from tests.test_sqlserver_auth_usage import sqlserver_api,add_account,clerk_headers

URL="/hiv/vl/{area}/tested_samples_by_{dimension}/"


@pytest.fixture
def vl_dimensions(sqlserver_api):
    app=sqlserver_api
    app.config["PERMISSIONS_ENFORCED"]=True
    conn=app.sqlserver_connection
    conn.exec_driver_sql("""CREATE TABLE dbo.VlData (
       id int IDENTITY(1,1) NOT NULL PRIMARY KEY, RequestID varchar(26), FIRSTNAME varchar(31),
       AnalysisDateTime datetime, RegisteredDateTime datetime, AuthorisedDateTime datetime,
       LIMSSpecimenSourceCode varchar(10), LIMSSpecimenSourceDesc varchar(50), LIMSAnalyzerCode varchar(10),
       RequestingProvinceName varchar(50),RequestingDistrictName varchar(50),RequestingFacilityName varchar(50),
       TestingProvinceName varchar(50),TestingDistrictName varchar(50),TestingFacilityName varchar(50),
       TestingFacilityCode varchar(15),AgeInYears int);""")
    db.engines['vl']=conn
    add_account('sql-vl-dims','vl')
    app.vl_dimension_headers=clerk_headers('sql-vl-dims',dashboards=['vl'])
    try:
        yield app
    finally:
        db.session.remove()
        db.engines.pop('vl',None)


def add(app,code='PL',description='Plasma',equipment='C680A',stamp='2026-10-10',*,province='Niassa',lab='LAB1',age=30):
    app.sqlserver_connection.exec_driver_sql("""INSERT dbo.VlData (
      RequestID,FIRSTNAME,AnalysisDateTime,RegisteredDateTime,AuthorisedDateTime,
      LIMSSpecimenSourceCode,LIMSSpecimenSourceDesc,LIMSAnalyzerCode,
      RequestingProvinceName,RequestingDistrictName,RequestingFacilityName,
      TestingProvinceName,TestingDistrictName,TestingFacilityName,TestingFacilityCode,AgeInYears)
      VALUES ('private-request','Private patient',?,'20260801','20261101',?,?,?,?,'District','Health Centre',
       'Testing Province','Testing District',?,?,?);""",
       (datetime.fromisoformat(stamp) if stamp else None,code,description,equipment,province,'Laboratory '+lab,lab,age))


def get(app,dimension='specimen_type',area='summary',**kwargs):
    return app.test_client().get(URL.format(area=area,dimension=dimension),headers=app.vl_dimension_headers,
        query_string={'interval_dates':'2026-10-01,2026-10-31',**kwargs})


def grouped(body,key):
    return {row[key]:row['total'] for row in body}


@pytest.mark.parametrize('area',['summary','facilities','laboratories'])
def test_specimen_groups_padded_codes_sat_descriptions_unknown_conflicts_and_conservation(vl_dimensions,area):
    app=vl_dimensions
    cases=[(' PL  ','Plasma','plasma'),('psc','Plasma Seco','plasma'),('SAT','Plasma','plasma'),
           ('DBS','Sangue Seco em Papel de Filtro','dried_blood_spot'),('DBS','Mancha de sangue seco','dried_blood_spot'),
           ('SAT','Sangue Total','whole_blood'),('SA','Sangue','whole_blood'),
           ('SAT',None,'ambiguous'),('SAT','unknown-description','ambiguous'),('PL','Sangue Total','ambiguous'),
           ('PL','Urina e Sangue','ambiguous'),('PL',None,'plasma'),(None,'Plasma','plasma'),
           ('LP','Liquido pleural','other'),('COOL',None,'other'),(None,None,'unknown'),('  ','  ','unknown')]
    for code,desc,expected in cases:
        add(app,code,desc)
    add(app,stamp=None)
    add(app,stamp='2026-11-01')
    response=get(app,area=area)
    assert response.status_code==200,response.data
    body=response.get_json()
    expected={key:sum(c[2]==key for c in cases) for key in {c[2] for c in cases}}
    assert grouped(body,'specimen_group')==expected
    assert sum(row['total'] for row in body)==len(cases)
    assert 'private-request' not in response.get_data(as_text=True) and 'Private patient' not in response.get_data(as_text=True)
    if area=='facilities': assert {r['requesting_facility'] for r in body}=={'Niassa'}
    if area=='laboratories': assert {r['testing_facility'] for r in body}=={'Laboratory LAB1'}


@pytest.mark.parametrize('area',['summary','facilities','laboratories'])
def test_equipment_families_every_supplied_alias_and_other_codes(vl_dimensions,area):
    cases={ 'cobas_6800':['C680A','C6800'], 'alinity':['ALNTY','ALNTA','ALNTB','ALINK'],
           'panther':['PNTHA','PNTHC','PNTHR'], 'm2000':['M2000','M200A','M200B'],
           'mpima_pima':['MPIMA','PIMA '], 'genexpert':['GENEX','GENED'],
           'other':['FACSC','COBAS','BC-AU'], 'unknown':[None,'  '] }
    for codes in cases.values():
        for code in codes: add(vl_dimensions,equipment=code)
    response=get(vl_dimensions,dimension='equipment',area=area)
    assert response.status_code==200,response.data
    assert grouped(response.get_json(),'equipment_group')=={key:len(codes) for key,codes in cases.items()}


@pytest.mark.parametrize('dimension',['specimen_type','equipment'])
def test_analysis_date_inclusive_end_and_location_lab_age_filters(vl_dimensions,dimension):
    app=vl_dimensions
    add(app,stamp='2026-10-01',age=14)
    add(app,stamp='2026-10-31T23:59:59',province='Maputo',lab='LAB2')
    add(app,stamp='2026-11-01')
    response=get(app,dimension=dimension)
    assert response.status_code==200 and sum(r['total'] for r in response.get_json())==2
    assert sum(r['total'] for r in get(app,dimension=dimension,province='Niassa',district='District').get_json())==1
    assert get(app,dimension=dimension,province="Niassa' OR 1=1 --").get_json()==[]
    assert sum(r['total'] for r in get(app,dimension=dimension,lab_code='LAB2').get_json())==1
    assert sum(r['total'] for r in get(app,dimension=dimension,age_range='15,49').get_json())==1
    assert sum(r['total'] for r in get(app,dimension=dimension,area='laboratories',province='Testing Province').get_json())==2
    body=get(app,dimension=dimension,area='facilities',province='Niassa',disaggregation='true').get_json()
    assert {r['requesting_facility'] for r in body}=={'District'}


@pytest.mark.parametrize('enforced',[False,True])
def test_legacy_facility_privileges_and_immediate_account_revocation(vl_dimensions,enforced):
    app=vl_dimensions
    app.config.update(PERMISSIONS_ENFORCED=enforced,REPORT_CACHE_ENABLED=True)
    add(app)
    for dimension in ('specimen_type','equipment'):
        assert get(app,dimension=dimension,area='facilities',facility_type='health_facility',health_facility='Health Centre').status_code==(200 if enforced else 403)
    db.session.get(User,'sql-vl-dims').is_active=False
    db.session.commit()
    for area in ('summary','facilities','laboratories'):
        for dimension in ('specimen_type','equipment'):
            assert get(app,dimension=dimension,area=area).status_code==401


@pytest.mark.parametrize('query',[{'interval_dates':'bad'},{'interval_dates':'2026-11-01,2026-10-01'},
    {'age_range':'49,15'},{'facility_type':'unknown'}])
def test_invalid_filters_are_400_before_report_execution(vl_dimensions,query):
    assert get(vl_dimensions,**query).status_code==400
