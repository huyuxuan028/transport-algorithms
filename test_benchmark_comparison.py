import copy
import json
import tempfile
import unittest
from pathlib import Path

from run_benchmark_comparison import load_cases, run_one, verify_result
from solver import schedule
from test_solver import ready


class ComparisonTests(unittest.TestCase):
    def instance(self):
        data = ready()
        data['model'].update(time_horizon_minutes=960,min_stops_per_trip=1)
        data['reference_transports'] = schedule([[[1]],[[2]],[[3,4]],[],[]],data)
        return data

    def test_dataset_selection_and_horizon_are_explicit(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory)/'tiny.json'
            data = self.instance()
            data['model']['time_horizon_minutes'] = None
            path.write_text(json.dumps(data),encoding='utf-8')
            with self.assertRaisesRegex(ValueError,'finite agreed horizon'):
                load_cases(instance=path)
            selected = load_cases(instance=path,horizon=960)
            self.assertEqual(selected['tiny']['horizon_minutes'],960)
            self.assertEqual(selected['tiny']['metric'],'distance_matrix_only')
            self.assertNotEqual(selected['tiny']['source_sha256'],selected['tiny']['effective_sha256'])

    def test_partial_or_road_manifest_is_not_a_dorina_suite(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory)/'manifest.json'
            path.write_text(json.dumps({'instances':[dict(file='000.json',sha256='fake')]}),encoding='utf-8')
            with self.assertRaisesRegex(ValueError,'test_3001'):
                load_cases(manifest=path)

    def test_both_ranking_arms_return_validated_plans(self):
        data = self.instance()
        for arm in ('feasibility_first','horizon_penalty_5'):
            with self.subTest(arm=arm):
                result = run_one(data,0,arm,4,3)
                final = verify_result(data,result,0,arm,4,3)
                self.assertTrue(final['feasible'])

    def test_rejects_truncated_runs_and_tampered_settings_or_costs(self):
        data = self.instance()
        result = run_one(data,0,'horizon_penalty_5',4,3)
        truncated = copy.deepcopy(result)
        truncated['history'].pop()
        with self.assertRaisesRegex(ValueError,'generations'):
            verify_result(data,truncated,0,'horizon_penalty_5',4,3)
        wrong_arm = copy.deepcopy(result)
        wrong_arm['horizon_penalty_eur_per_minute'] = None
        with self.assertRaisesRegex(ValueError,'settings'):
            verify_result(data,wrong_arm,0,'horizon_penalty_5',4,3)
        wrong_cost = copy.deepcopy(result)
        wrong_cost['validation']['cost']['total_eur'] += 1
        with self.assertRaisesRegex(ValueError,'disagree'):
            verify_result(data,wrong_cost,0,'horizon_penalty_5',4,3)


if __name__=='__main__':
    unittest.main()
