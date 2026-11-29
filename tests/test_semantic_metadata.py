import json
import pytest
from app.config import settings
from app.money import extract_contract_money
from app.semantic_metadata import MoneySelection, financial_candidates, context_packet, refine_money


@pytest.fixture
def semantic(monkeypatch):
    monkeypatch.setattr(settings, 'semantic_metadata_enabled', True)
    monkeypatch.setattr(settings, 'openai_api_key', 'unit-test-placeholder')
    monkeypatch.setattr(settings, 'openai_model', 'unit-test-placeholder')
    monkeypatch.setattr(settings, 'semantic_metadata_max_chars', 12000)


def page(text, number=1):
    return {'text': text, 'number': number, 'method': 'native'}


def test_unfamiliar_label_semantic_selection_is_exact_and_bounded(semantic, monkeypatch):
    pages = [page('Commercial commitment for the complete engagement: USD 456,789.12\nThis covers the entire services agreement.')]
    calls = []
    def select(packet):
        calls.append(packet)
        candidate = packet['candidates'][0]
        return MoneySelection(candidate_id=candidate['id'], basis='contract_total', explanation='Complete engagement commitment.', confidence=.94), {'input_tokens': 240, 'output_tokens': 65}
    monkeypatch.setattr('app.semantic_metadata._select', select)
    money = refine_money(pages, extract_contract_money(pages))
    assert money['amount'] == '456789.12'
    assert money['evidence'] in pages[0]['text']
    assert money['method'] == 'targeted-semantic-money-v1'
    assert money['semantic_assessment']['token_usage']['input_tokens'] == 240
    assert len(calls) == 1


def test_clear_native_total_never_requires_ai(semantic, monkeypatch):
    def unexpected(_):
        raise AssertionError('No call needed for clear explicit monetary evidence')
    monkeypatch.setattr('app.semantic_metadata._select', unexpected)
    pages = [page('Total contract value: USD 123,456.78')]
    result = refine_money(pages, extract_contract_money(pages))
    assert result['method'] == 'contextual-money-v2'


def test_long_portfolio_context_is_not_sent_to_model(semantic):
    pages = [page('Unrelated legal text. ' * 10000, n) for n in range(1, 231)]
    pages[179] = page('Commercial commitment: EUR 140,000.55', 180)
    candidates = financial_candidates(pages)
    packet, selected = context_packet(candidates, 2500)
    assert selected[0]['page'] == 180
    assert len(json.dumps(packet, ensure_ascii=False)) <= 2500
    assert 'Unrelated legal text.' not in json.dumps(packet)


def test_template_evidence_is_not_submitted(semantic):
    candidates = financial_candidates([page('EXHIBIT F, SAMPLE OPTION LETTER\nTotal contract value: USD 0.00')])
    assert candidates == []


def test_unknown_candidate_and_low_confidence_cannot_invent_amount(semantic, monkeypatch):
    pages = [page('Commercial commitment: USD 10,000')]
    original = extract_contract_money(pages)
    for identifier, confidence in [('invented-source', .99), (financial_candidates(pages)[0]['id'], .45)]:
        monkeypatch.setattr('app.semantic_metadata._select', lambda _, i=identifier, c=confidence: (MoneySelection(candidate_id=i, basis='contract_total', explanation='Unverified', confidence=c), {}))
        result = refine_money(pages, original)
        assert result['amount'] is None
        assert result['status'] == 'NOT_FOUND'


def test_model_preference_cannot_resolve_real_conflicting_totals(semantic, monkeypatch):
    pages = [page('Contract value: USD 10,000', 1), page('Contract value: USD 20,000', 2)]
    monkeypatch.setattr('app.semantic_metadata._select', lambda p: (MoneySelection(candidate_id=p['candidates'][0]['id'], basis='contract_total', explanation='Prefer first one', confidence=.99), {}))
    result = refine_money(pages, extract_contract_money(pages))
    assert result['status'] == 'NEEDS_REVIEW'
    assert result['amount'] is None
    assert 'semantic_assessment' in result


def test_progressive_refinement_has_two_call_and_total_input_bounds(semantic, monkeypatch):
    pages = [page(f'Commercial commitment item {i}: USD {10000+i}\n'+('Review source conditions. '*18), i+1) for i in range(40)]
    calls = []
    def select(packet):
        calls.append(packet)
        return MoneySelection(basis='not_established', explanation='More context required', confidence=.2, needs_more_context=True), {}
    monkeypatch.setattr('app.semantic_metadata._select', select)
    result = refine_money(pages, extract_contract_money(pages))
    assert len(calls) == 2
    assert sum(len(json.dumps(packet, ensure_ascii=False)) for packet in calls) <= settings.semantic_metadata_max_chars
    first_ids = {c['id'] for c in calls[0]['candidates']}
    assert not first_ids.intersection(c['id'] for c in calls[1]['candidates'])
    assert result['amount'] is None


def test_provider_errors_do_not_expose_secrets(semantic, monkeypatch):
    pages = [page('Commercial commitment: USD 10,000')]
    def failed(_):
        raise RuntimeError('private-provider-header')
    monkeypatch.setattr('app.semantic_metadata._select', failed)
    result = refine_money(pages, extract_contract_money(pages))
    assert 'private-provider-header' not in json.dumps(result)
    assert result['semantic_assessment']['status'] == 'UNAVAILABLE'
