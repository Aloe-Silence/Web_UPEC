"""Dashboard integration tests without loading a licensed inference engine."""

import ast
from pathlib import Path
from types import SimpleNamespace
import unittest
import pandas as pd

try:
    import plotly.graph_objects as go
except ImportError:
    go = None

from pipeline_assessment import (
    dominance_margin, identify_tsw_periods, input_state_label, model_state_id,
)

ROOT = Path(__file__).resolve().parents[1]


def load_helpers():
    source = ROOT / 'pipeline_web_final.py'
    tree = ast.parse(source.read_text(encoding='utf-8'))
    names = {'TIME_STEP_YEARS', 'TARGET_STATES', 'STATE_STYLE',
             'MODEL_INPUT_NODE_IDS', 'NODE_LABELS', 'SCENARIO_COLORS'}
    nodes = [n for n in tree.body if isinstance(n, ast.FunctionDef) or (
        isinstance(n, ast.Assign) and any(isinstance(t, ast.Name) and t.id in names
                                         for t in n.targets))]
    scope = dict(pd=pd, go=go, identify_tsw_periods=identify_tsw_periods,
                 dominance_margin=dominance_margin, input_state_label=input_state_label,
                 model_state_id=model_state_id)
    exec(compile(ast.Module(body=nodes, type_ignores=[]), str(source), 'exec'), scope)
    return scope


class WebFunctionTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.helpers = load_helpers()

    def test_prediction_export_contains_unrounded_margin(self):
        class Net:
            def set_slice_count(self, count): pass
            def clear_all_evidence(self): pass
        evidence = {}
        model = SimpleNamespace(
            net=Net(), set_current_conditions=lambda values: evidence.update(values),
            predict_corrosion=lambda: {'t=0': {'Low': .40000001,
                                             'Moderate': .4, 'High': .19999999}})
        data = self.helpers['run_prediction'](
            model, {'X15': 'Inadequate protection'}, 2007, 1)
        self.assertEqual(evidence['X15'], 'High')
        self.assertLess(data.iloc[0]['Dominance margin D(t)'], 0)
        self.assertFalse(data.iloc[0]['Within TSW'])
        self.assertIn('Dominance margin D(t)', data.to_csv(index=False))

    def test_protection_states_are_accepted_by_service(self):
        source = ROOT / 'pipeline_dbn_service.py'
        tree = ast.parse(source.read_text(encoding='utf-8'))
        cls = next(n for n in tree.body if isinstance(n, ast.ClassDef)
                   and n.name == 'PipelineCorrosionDBN')
        method = next(n for n in cls.body if isinstance(n, ast.FunctionDef)
                      and n.name == 'set_current_conditions')
        scope = {'Dict': dict, 'model_state_id': model_state_id}
        exec(compile(ast.Module(body=[method], type_ignores=[]), str(source), 'exec'), scope)
        evidence = {}
        model = SimpleNamespace(net=SimpleNamespace(
            set_evidence=lambda node, state: evidence.update({node: state})))
        scope['set_current_conditions'](model, {'X15': 'Adequate protection', 'X16': 'Low'})
        self.assertEqual(evidence, {'X15': 'Low', 'X16': 'Low'})
        scope['set_current_conditions'](model, {'X15': 'Inadequate protection'})
        self.assertEqual(evidence['X15'], 'High')

    @unittest.skipIf(go is None, 'Plotly is not installed')
    def test_chart_keeps_disjoint_runs_singletons_and_absence(self):
        data = pd.DataFrame([
            (2007, .2, .6, .2), (2009, .2, .6, .2),
            (2011, .6, .3, .1), (2013, .2, .6, .2),
            (2015, .2, .6, .2), (2017, .1, .3, .6),
        ], columns=['Year', 'Low', 'Moderate', 'High'])
        singleton = data.copy()
        singleton.loc[:, ['Low', 'Moderate', 'High']] = [.6, .3, .1]
        singleton.loc[2, ['Low', 'Moderate', 'High']] = [.2, .6, .2]
        absent = singleton.copy()
        absent.loc[:, ['Low', 'Moderate', 'High']] = [.6, .3, .1]
        chart = self.helpers['scenario_tsw_bar_figure'](
            {'base': data, 'single': singleton, 'absent': absent}, 'X15', 'base')
        bars = chart.data[0]
        self.assertEqual(list(bars.base)[:2], [2007, 2013])
        self.assertEqual(list(bars.x)[:2], [2, 2])
        self.assertEqual(list(bars.x)[2:], [0, 0])
        self.assertTrue(any(t.type == 'scatter' and list(t.x) == [2011]
                            for t in chart.data))

    @unittest.skipIf(go is None, 'Plotly is not installed')
    def test_single_slice_not_expanded_to_artificial_duration(self):
        chart = go.Figure()
        self.helpers['add_tsw_bands'](chart, [dict(start=2017, end=2017, points=1)])
        self.assertEqual(chart.layout.shapes[0].x0, 2017)
        self.assertEqual(chart.layout.shapes[0].x1, 2017)


if __name__ == '__main__':
    unittest.main()
