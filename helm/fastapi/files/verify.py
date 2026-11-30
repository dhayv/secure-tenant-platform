"""Check the sample API without printing credentials or document contents."""
import json
import os
import urllib.error
import urllib.request

base = os.environ['API_URL']
keys = json.loads(os.environ['TENANT_API_KEYS'])
assert keys, 'No tenant credentials configured'


def request(path, expected, key=None, body=None):
    headers = {'Authorization': f'Bearer {key}'} if key else {}
    if body is not None:
        headers['Content-Type'] = 'application/json'
    req = urllib.request.Request(base + path, headers=headers,
                                 data=json.dumps(body).encode() if body is not None else None)
    try:
        with urllib.request.urlopen(req, timeout=10) as response:
            status, data = response.status, json.load(response)
    except urllib.error.HTTPError as error:
        status, data = error.code, None
    assert status == expected, f'{path}: expected {expected}, got {status}'
    return data


assert request('/health', 200) == {'status': 'alive'}
request('/documents', 401)
request('/documents/doc-1', 401)
for tenant, key in keys.items():
    documents = request('/documents', 200, key)
    expected_id = {'tenant-a': 'doc-1', 'tenant-b': 'doc-2'}[tenant]
    assert [doc['id'] for doc in documents] == [expected_id], 'Incorrect tenant document list'
    assert all(doc['tenant_id'] == tenant for doc in documents), 'Cross-tenant document leak'
    assert request('/documents/' + expected_id, 200, key)['tenant_id'] == tenant
    other_id = 'doc-2' if tenant == 'tenant-a' else 'doc-1'
    request('/documents/' + other_id, 404, key)
    request('/documents/nonexistent', 404, key)
    if os.environ.get('MODEL_DIGEST'):
        request('/model', 401)
        request('/classify', 401, body={'text': 'refund invoice'})
        assert request('/model', 200, key)['model_digest'] == os.environ['MODEL_DIGEST']
        result = request('/classify', 200, key, {'text': 'refund invoice'})
        assert result['tenant_id'] == tenant
        assert result['model_digest'] == os.environ['MODEL_DIGEST']
        assert result['label'] == 'billing', 'Model behavior smoke test failed'
print('Health and tenant authorization checks passed')
