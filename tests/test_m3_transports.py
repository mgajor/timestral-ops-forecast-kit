import os
import sys
import unittest
from datetime import date, timedelta
from pathlib import Path

from fastapi.testclient import TestClient
from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client

from service.api import create_app
from service.engine import ForecastEngine

ROOT = Path(__file__).resolve().parents[1]


def payload(length=7):
    origin = date(2026, 10, 26)
    return {"as_of": str(origin), "dates": [str(origin - timedelta(days=i)) for i in reversed(range(length))],
            "horizon": 7, "context": [12] * length, "scenario": "Tuesday release"}


class HttpContractTest(unittest.TestCase):
    def test_invalid_and_stale_payloads_do_not_leak_raw_inputs(self):
        with TestClient(create_app(ForecastEngine("5M"))) as client:
            raw = payload()
            raw["context"][0] = 'do-not-echo'
            response = client.post('/forecast', json=raw)
            self.assertEqual(response.status_code, 422)
            self.assertEqual(response.json()['error']['code'], 'invalid_request')
            self.assertNotIn('do-not-echo', response.text)
            raw = payload()
            raw['context'][-3:] = [None] * 3
            response = client.post('/forecast', json=raw)
            self.assertEqual(response.status_code, 422)
            self.assertEqual(response.json()['error']['code'], 'stale_data')
            self.assertEqual(client.get('/demo/support?horizon=99').status_code, 422)

    @unittest.skipUnless(os.environ.get('TIMESTRAL_SMOKE') == '1', 'requires cached 5M checkpoint')
    def test_demo_returns_staffing_and_two_revops_scenarios(self):
        with TestClient(create_app(ForecastEngine("5M"))) as client:
            self.assertEqual(client.get('/health').json()['model_status'], 'cold')
            response = client.get('/demo/support?horizon=7')
            self.assertEqual(response.status_code, 200, response.text[:500])
            support = response.json()
            self.assertEqual((support['method'], len(support['quantile_levels'])), ('timestral', 21))
            self.assertEqual(support['staffing_plan']['status'], 'recommended')
            self.assertEqual(set(support['staffing_plan']['days'][0]['queues'][0]['prediction_intervals']),
                             {'central_80', 'central_90'})
            self.assertEqual(client.get('/health').json()['model_status'], 'ready')
            response = client.get('/demo/revops?horizon=14')
            self.assertEqual(response.status_code, 200, response.text[:500])
            comparison = response.json()
            ship, delay = comparison['ship'], comparison['delay']
            self.assertEqual((ship['as_of'], ship['dates']), (delay['as_of'], delay['dates']))
            self.assertNotEqual(ship['quantiles'], delay['quantiles'])
            self.assertIn('brief', comparison)


class McpContractTest(unittest.IsolatedAsyncioTestCase):
    async def test_stdio_matches_http_on_errors_and_fallback(self):
        server = StdioServerParameters(command=sys.executable, args=['-m', 'integrations.mcp_server'], cwd=ROOT,
                                      env={'TIMESTRAL_MODEL': '5M', 'HF_HUB_OFFLINE': '1'})
        async with stdio_client(server) as (receive, send), ClientSession(receive, send) as session:
            await session.initialize()
            tools = {tool.name for tool in (await session.list_tools()).tools}
            self.assertTrue({'forecast_support_volume', 'forecast_revops', 'forecast', 'explain_forecast'} <= tools)
            with TestClient(create_app(ForecastEngine('5M'))) as client:
                normal = payload()
                stale = {**normal, 'context': [4] * 4 + [None] * 3}
                malformed = {**normal, 'horizon': 'bad'}
                for request in (normal, stale, malformed):
                    with self.subTest(request=request):
                        http = client.post('/forecast', json=request)
                        mcp = await session.call_tool('forecast', {'payload': request})
                        self.assertEqual(mcp.structuredContent, http.json())
                        self.assertEqual(mcp.isError, http.is_error)
            if os.environ.get('TIMESTRAL_SMOKE') == '1':
                support = await session.call_tool('forecast_support_volume', {'horizon': 7})
                self.assertFalse(support.isError, support.content)
                self.assertEqual(support.structuredContent['staffing_plan']['status'], 'recommended')
                explained = await session.call_tool('explain_forecast', {'result': support.structuredContent})
                self.assertFalse(explained.isError, explained.content)
                self.assertEqual(explained.structuredContent['method'], 'timestral')
                revops = await session.call_tool('forecast_revops', {'horizon': 14})
                self.assertFalse(revops.isError, revops.content)
                self.assertEqual(revops.structuredContent['ship']['method'], 'timestral')
