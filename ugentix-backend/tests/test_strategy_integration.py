from ai_engine.intelligence.strategy import build, validate
from app.schemas import QuickTestRequest


def test_url_only():
    assert QuickTestRequest(target_url='https://example.com').market_research


def test_no_evidence_no_model_call():
    assert build('x', 'https://example.com', [], [], {}, client=object())['status'] == 'unavailable'


def test_unknown_references_rejected():
    evidence = [{'id':'e1','url':'https://example.com'}]
    rows = [{'text':'proposal','evidence_ids':['e1'],'finding_ids':['f1']},
            {'text':'invented','evidence_ids':['fake']}, {'text':'bad dependency','evidence_ids':['e1'],'finding_ids':['fake']}]
    assert validate({'icp':rows}, evidence, [{'finding_id':'f1'}])['icp'] == rows[:1]
