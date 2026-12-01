import copy
import json
import tempfile
import unittest
from pathlib import Path

from scripts.run_benchmark_comparison import check_road_policy,load_cases,run_one,summaries,verify_result
from solver import make_fleet,schedule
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
        road = copy.deepcopy(data)
        for vehicle,(kind,kg,volume) in zip(road['vehicle_types'],
                [('caddy',680,3.1),('sprinter',1231,10.5),('man_tgl',5480,42.7)]):
            vehicle.update(id=kind,payload_kg=kg,volume_m3=volume)
        road['vehicles'] = make_fleet(road,[0,0,1,1,2])
        road['model']['fleet_mix_is_decision'] = False
        road.update(road_network={'provider':'pso_osm_matrix_import'},
                    coordinates_km=[[i,0] for i in range(5)],duration_matrix_s=road['distance_matrix_m'])
        del road['reference_transports']
        for case in (data,road):
            for arm in ('feasibility_first','horizon_penalty_5'):
                with self.subTest(road=case is road,arm=arm):
                    result = run_one(case,0,arm,4,3)
                    final = verify_result(case,result,0,arm,4,3)
                    self.assertTrue(final['feasible'])

    def test_stale_import_and_relaxed_hard_limits_are_rejected(self):
        data = self.instance()
        data['model'].update(min_stops_penalty_eur_per_customer=500.,volume_buffer=.1,
                             max_stops_per_trip=50,min_stops_per_trip=10)
        check_road_policy(data)
        for key,value in [('min_stops_penalty_eur_per_customer',2000.),('volume_buffer',0.),
                          ('max_stops_per_trip',51),('stop_count_mode','hard')]:
            changed = copy.deepcopy(data)
            changed['model'][key] = value
            with self.subTest(key=key),self.assertRaises(ValueError):
                check_road_policy(changed)

    def test_completed_report_keeps_failed_searches_in_denominator(self):
        with tempfile.TemporaryDirectory() as directory:
            rows = {}
            for arm,feasible in [('feasibility_first',True),('horizon_penalty_5',False)]:
                rows['day_5001',1,arm] = dict(case='day_5001',seed=1,arm=arm,
                    status='feasible' if feasible else 'no_feasible_solution',
                    real_cost_eur=1000 if feasible else None,penalty_eur=0 if feasible else None,
                    total_eur=1000 if feasible else None,evaluations=20012)
            progress = summaries(Path(directory),rows,2)
            self.assertEqual(progress['recorded'],2)
            self.assertEqual(progress['feasible'],1)
            self.assertEqual(progress['no_feasible_solution'],1)
            self.assertIn('old_ranking_only_feasible',(Path(directory)/'paired_differences.csv').read_text())
            self.assertTrue((Path(directory)/'REPORT.md').is_file())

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
        wrong_count = copy.deepcopy(result)
        wrong_count['evaluations'] += 1
        with self.assertRaisesRegex(ValueError,'accounting'):
            verify_result(data,wrong_count,0,'horizon_penalty_5',4,3)


if __name__=='__main__':
    unittest.main()
