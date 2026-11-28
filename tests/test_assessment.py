import ast
from pathlib import Path
import unittest
import pandas as pd

from pipeline_assessment import (
    dominance_margin, identify_tsw_periods, input_state_label, model_state_id,
)


def frame(rows):
    return pd.DataFrame(rows, columns=["Year", "Low", "Moderate", "High"])


class AssessmentTests(unittest.TestCase):
    def test_protection_mapping(self):
        for state, label in [("Low", "Adequate protection"),
                             ("High", "Inadequate protection")]:
            self.assertEqual(input_state_label("X15", state), label)
            self.assertEqual(model_state_id("X15", label), state)
            self.assertEqual(model_state_id("X15", state), state)
        self.assertEqual(input_state_label("X16", "Low"), "Low")

    def test_reference_trajectory(self):
        data = frame([
            (2015, .429858284, .347957851, .222183864),
            (2017, .362669709, .366612661, .270717630),
            (2019, .303798295, .375209669, .320992036),
            (2021, .253211072, .375315946, .371472982),
            (2023, .210288875, .368722195, .420988930),
        ])
        self.assertEqual(identify_tsw_periods(data),
                         [{"start": 2017, "end": 2021, "points": 3}])
        self.assertLess(dominance_margin(data).iloc[0], 0)

    def test_no_window(self):
        self.assertEqual(identify_tsw_periods(frame([
            (2015, .6, .3, .1), (2017, .1, .3, .6)])), [])

    def test_ties_singletons_and_multiple_runs(self):
        data = frame([(2007, .4, .4, .2), (2009, .6, .3, .1),
                      (2011, .2, .4, .4)])
        self.assertEqual(identify_tsw_periods(data), [
            {"start": 2007, "end": 2007, "points": 1},
            {"start": 2011, "end": 2011, "points": 1}])

    def test_unrounded_boundary(self):
        self.assertEqual(identify_tsw_periods(frame([
            (2007, .40000001, .4, .19999999)])), [])

    def test_whole_horizon_and_empty(self):
        self.assertEqual(identify_tsw_periods(frame([
            (2007, .2, .6, .2), (2009, .2, .6, .2)])),
            [{"start": 2007, "end": 2009, "points": 2}])
        self.assertEqual(identify_tsw_periods(frame([])), [])

    def test_invalid_data(self):
        for data in [frame([(2007, float('nan'), .5, .5)]),
                     frame([(2007, .5, .5, .5)]),
                     frame([(2007, .2, .6, .2), (2007, .2, .6, .2)])]:
            with self.assertRaises(ValueError):
                identify_tsw_periods(data)

    def test_multiple_windows_not_claimed_as_one_shift(self):
        # Load only pure UI helpers, avoiding Streamlit and PySMILE initialization.
        source = Path(__file__).resolve().parents[1] / 'pipeline_web_final.py'
        tree = ast.parse(source.read_text(encoding='utf-8'))
        names = {'format_tsw', 'primary_tsw', 'describe_tsw_change', 'format_onset_shift'}
        module = ast.Module(body=[n for n in tree.body
                                 if isinstance(n, ast.FunctionDef) and n.name in names],
                            type_ignores=[])
        scope = {}
        exec(compile(module, str(source), 'exec'), scope)
        periods = [{"start": 2007, "end": 2007, "points": 1},
                   {"start": 2011, "end": 2013, "points": 2}]
        self.assertIn('multiple', scope['format_onset_shift'](periods, periods))
        self.assertIn('2007; 2011-2013', scope['describe_tsw_change'](periods, periods))


if __name__ == '__main__':
    unittest.main()
