"""Unit and integration tests for cross_evaluate_pso.py and import_pso_dataset.py."""
from __future__ import annotations

import csv, importlib.util, json, tempfile, unittest
from pathlib import Path

import solver
from cross_evaluate_pso import audit_pso_plans, evaluate_ga_with_pso, evaluate_pso_with_ga, load_pso_osm_day_as_ga_instance, write_audit_outputs
from import_pso_dataset import convert, resolve_dataset_dir

ROOT = Path(__file__).resolve().parents[1]
PSO_ROOT = ROOT.parent / 'industrial-transport'
DAY_5001 = PSO_ROOT / 'cache/osm_days/test100/day_5001'
PLAN_5001_S1 = PSO_ROOT / 'comparison/test100/plans/T_trips_c2_i0.2_s80__day_5001__s1.json'
PLAN_5001_S2 = PSO_ROOT / 'comparison/test100/plans/T_trips_c2_i0.2_s80__day_5001__s2.json'
PSO_OSM_DIR = PSO_ROOT / 'data/osm'
PSO_OSM_SOL = PSO_ROOT / 'output/best_solution.json'
PSO_TEST_3001 = PSO_ROOT / 'instances/test/test_3001'
HAS_NUMPY = importlib.util.find_spec('numpy') is not None


def _make_synthetic_road_instance(max_stops: int = 50, horizon: float = 960.0) -> dict:
    vtypes = [
        {'id':'van','payload_kg':1000.0,'volume_m3':10.0,'fuel_l_per_100km':10.0,'hourly_wage_eur':20.0,'speed_kmh':40.0},
        {'id':'box','payload_kg':2000.0,'volume_m3':20.0,'fuel_l_per_100km':14.0,'hourly_wage_eur':22.0,'speed_kmh':38.0},
        {'id':'truck','payload_kg':4000.0,'volume_m3':30.0,'fuel_l_per_100km':18.0,'hourly_wage_eur':25.0,'speed_kmh':35.0},
    ]
    fixed = [0,0,1,1,2]
    vehicles = [dict(vtypes[t], id=f"{vtypes[t]['id']}-{i + 1}", type_id=vtypes[t]['id']) for i,t in enumerate(fixed)]
    customers = [{'id':0,'x':0.0,'y':0.0,'weight_kg':0.0,'volume_m3':0.0,'service_minutes':0.0}]
    for i in range(1, 5): customers.append({'id':i,'x':float(i),'y':0.0,'weight_kg':100.0,'volume_m3':2.3,'service_minutes':10.0})
    n = len(customers)
    dist = [[0.0 if i == j else 10000.0 for j in range(n)] for i in range(n)]
    dur = [[0.0 if i == j else 900.0 for j in range(n)] for i in range(n)]
    inst = {
        'schema_version': 3, 'name': 'day_9999', 'seed': 9999, 'fleet_size': 5,
        'vehicle_types': vtypes, 'fixed_fleet_type_indices': fixed, 'vehicles': vehicles, 'customers': customers,
        'distance_matrix_m': dist, 'duration_matrix_s': dur,
        'road_network': {'provider': 'synthetic_test'},
        'model': {'volume_buffer': 0.1, 'fuel_eur_per_l': 2.0, 'shift_minutes': 480.0, 'overtime_multiplier': 2.0, 'time_horizon_minutes': horizon, 'min_stops_per_trip': 2, 'max_stops_per_trip': max_stops, 'stop_count_mode': 'soft', 'min_stops_penalty_eur_per_customer': 500.0, 'schedule_average_speed_kmh': 40.0},
    }
    inst['reference_transports'] = solver.schedule([[[1,2],[3,4]],[],[],[],[]], inst, vehicles)
    solver.validate_instance(inst)
    return inst


class TestCrossEvaluatorSynthetic(unittest.TestCase):
    def test_clean_test100_plan_passes_cost_and_hard_limits(self):
        inst = _make_synthetic_road_instance()
        expected_cost = solver.evaluate_costs(inst['reference_transports'], inst['vehicles'], inst)['real_cost_eur']
        with tempfile.TemporaryDirectory() as tmp:
            plan_path = Path(tmp) / 'M__day_9999__s1.json'
            plan_path.write_text(json.dumps({'method':'T_trips','instance':'day_9999','seed':1,'reported':{'real_cost':expected_cost,'penalty':0.0,'objective':expected_cost,'feasible':1},'trips':[{'vehicle_id':1,'customers':[1,2]},{'vehicle_id':1,'customers':[3,4]}]}), encoding='utf-8')
            res = evaluate_pso_with_ga(plan_path, inst)
        self.assertTrue(res['cost_matches'])
        self.assertFalse(res['breaks_ga_hard_limits'])
        self.assertTrue(res['ga_strict_feasible'])
        self.assertEqual(res['hard_limit_violations'], [])
        self.assertAlmostEqual(res['cost_difference_eur'], 0.0, places=4)

    def test_volume_reserve_violation_still_matches_cost_and_flags_hard_limit(self):
        inst = _make_synthetic_road_instance()
        # 4 customers * 2.3 m3 = 9.2 m3 > 9.0 m3 usable (90% of 10 m3), <= 10.0 m3 physical
        sched = solver.schedule([[[1,2,3,4]],[],[],[],[]], inst, inst['vehicles'])
        expected_cost = solver.evaluate_costs(sched, inst['vehicles'], inst)['real_cost_eur']
        with tempfile.TemporaryDirectory() as tmp:
            plan_path = Path(tmp) / 'M__day_9999__s2.json'
            plan_path.write_text(json.dumps({'method':'T_trips','instance':'day_9999','seed':2,'reported':{'real_cost':expected_cost,'penalty':20.0,'objective':expected_cost + 20.0,'feasible':1},'trips':[{'vehicle_id':1,'customers':[1,2,3,4]}]}), encoding='utf-8')
            res = evaluate_pso_with_ga(plan_path, inst)
        self.assertTrue(res['cost_matches'])
        self.assertTrue(res['breaks_ga_hard_limits'])
        self.assertFalse(res['ga_strict_feasible'])
        self.assertEqual(res['hard_limit_violations'], ['usable_volume'])
        self.assertTrue(res['within_physical_volume'])
        self.assertFalse(res['within_volume_buffer'])
        self.assertAlmostEqual(res['volume_overflow_m3'], 0.2, places=4)

    def test_max_stops_and_horizon_violations_reported_together(self):
        inst = _make_synthetic_road_instance(max_stops=3, horizon=60.0)
        sched = solver.schedule([[[1,2,3,4]],[],[],[],[]], inst, inst['vehicles'])
        expected_cost = solver.evaluate_costs(sched, inst['vehicles'], inst)['real_cost_eur']
        with tempfile.TemporaryDirectory() as tmp:
            plan_path = Path(tmp) / 'M__day_9999__s3.json'
            plan_path.write_text(json.dumps({'method':'T_trips','instance':'day_9999','seed':3,'reported':{'real_cost':expected_cost,'penalty':100.0,'objective':expected_cost + 100.0,'feasible':1},'trips':[{'vehicle_id':1,'customers':[1,2,3,4]}]}), encoding='utf-8')
            res = evaluate_pso_with_ga(plan_path, inst)
        self.assertTrue(res['cost_matches'])
        self.assertTrue(res['breaks_ga_hard_limits'])
        self.assertIn('usable_volume', res['hard_limit_violations'])
        self.assertIn('max_stops', res['hard_limit_violations'])
        self.assertIn('workday_horizon', res['hard_limit_violations'])

    def test_audit_pso_plans_and_outputs(self):
        inst = _make_synthetic_road_instance()
        c_ok = solver.evaluate_costs(inst['reference_transports'], inst['vehicles'], inst)['real_cost_eur']
        c_ov = solver.evaluate_costs(solver.schedule([[[1,2,3,4]],[],[],[],[]], inst, inst['vehicles']), inst['vehicles'], inst)['real_cost_eur']
        with tempfile.TemporaryDirectory() as tmp:
            t = Path(tmp)
            inst_dir = t / 'inst'; plans_dir = t / 'plans'; inst_dir.mkdir(); plans_dir.mkdir()
            (inst_dir / 'day_9999.json').write_text(json.dumps(inst), encoding='utf-8')
            (plans_dir / 'M__day_9999__s1.json').write_text(json.dumps({'method':'M','instance':'day_9999','seed':1,'reported':{'real_cost':c_ok,'penalty':0.0,'objective':c_ok,'feasible':1},'trips':[{'vehicle_id':1,'customers':[1,2]},{'vehicle_id':1,'customers':[3,4]}]}), encoding='utf-8')
            (plans_dir / 'M__day_9999__s2.json').write_text(json.dumps({'method':'M','instance':'day_9999','seed':2,'reported':{'real_cost':c_ov,'penalty':20.0,'objective':c_ov + 20.0,'feasible':1},'trips':[{'vehicle_id':1,'customers':[1,2,3,4]}]}), encoding='utf-8')
            rows, summary = audit_pso_plans(plans_dir, instances_dir=inst_dir)
            csv_out = t / 'audit.csv'; md_out = t / 'audit.md'
            write_audit_outputs(rows, summary, output_csv=csv_out, output_md=md_out)
            self.assertEqual(summary['plans_audited'], 2)
            self.assertEqual(summary['cost_matches'], 2)
            self.assertEqual(summary['ga_strict_feasible'], 1)
            self.assertEqual(summary['breaks_ga_hard_limits'], 1)
            self.assertEqual(summary['violation_counts'], {'usable_volume': 1})
            with csv_out.open(encoding='utf-8') as f: csv_rows = list(csv.DictReader(f))
            self.assertEqual(len(csv_rows), 2)
            self.assertIn('usable_volume', md_out.read_text(encoding='utf-8'))


class TestRealPSOTest100Integration(unittest.TestCase):
    @unittest.skipUnless(DAY_5001.is_dir() and PLAN_5001_S1.is_file(), 'Requires sibling industrial-transport OSM test100 day_5001')
    def test_day_5001_seed1_cost_matches_and_flags_usable_volume(self):
        inst = load_pso_osm_day_as_ga_instance(DAY_5001)
        res = evaluate_pso_with_ga(PLAN_5001_S1, inst)
        self.assertAlmostEqual(res['ga_real_cost_eur'], 1337.0238, places=4)
        self.assertTrue(res['cost_matches'])
        self.assertTrue(res['breaks_ga_hard_limits'])
        self.assertEqual(res['hard_limit_violations'], ['usable_volume'])
        self.assertAlmostEqual(res['volume_overflow_penalty_eur'], 0.08, places=4)
        self.assertTrue(res['within_horizon'])

    @unittest.skipUnless(DAY_5001.is_dir() and PLAN_5001_S2.is_file(), 'Requires sibling industrial-transport OSM test100 day_5001')
    def test_day_5001_seed2_passes_all_ga_hard_limits(self):
        inst = load_pso_osm_day_as_ga_instance(DAY_5001)
        res = evaluate_pso_with_ga(PLAN_5001_S2, inst)
        self.assertTrue(res['cost_matches'])
        self.assertFalse(res['breaks_ga_hard_limits'])
        self.assertTrue(res['ga_strict_feasible'])
        self.assertEqual(res['hard_limit_violations'], [])

    @unittest.skipUnless(HAS_NUMPY and DAY_5001.is_dir() and (PSO_ROOT / 'src/data_loader.py').is_file(), 'Requires numpy and sibling industrial-transport repo')
    def test_ga_to_pso_roundtrip_on_day_5001(self):
        inst = load_pso_osm_day_as_ga_instance(DAY_5001)
        ga_cost = solver.evaluate_costs(inst['reference_transports'], inst['vehicles'], inst)['real_cost_eur']
        with tempfile.TemporaryDirectory() as tmp:
            sol_path = Path(tmp) / 'day_5001_ref.json'
            sol_path.write_text(json.dumps(inst), encoding='utf-8')
            res = evaluate_ga_with_pso(sol_path, DAY_5001, pso_repo_dir=PSO_ROOT)
        self.assertAlmostEqual(res['pso_true_cost_eur'], ga_cost, places=2)
        self.assertEqual(res['check_errors'], [])

    @unittest.skipUnless(PSO_OSM_DIR.is_dir() and PSO_OSM_SOL.is_file(), 'Requires sibling industrial-transport data/osm and output/best_solution.json')
    def test_legacy_best_solution_on_data_osm(self):
        inst = load_pso_osm_day_as_ga_instance(PSO_OSM_DIR)
        res = evaluate_pso_with_ga(PSO_OSM_SOL, inst)
        self.assertTrue(res['cost_matches'])
        self.assertAlmostEqual(res['pso_reported_real_cost_eur'], res['ga_real_cost_eur'], places=2)

    @unittest.skipUnless(PSO_TEST_3001.is_dir(), 'Requires sibling industrial-transport instances/test/test_3001')
    def test_legacy_import_pso_dataset_test_3001(self):
        self.assertEqual(resolve_dataset_dir(PSO_TEST_3001), PSO_TEST_3001)
        inst, check, pso_check = convert(PSO_TEST_3001, name='test_3001', seed=3001)
        self.assertEqual(len(inst['customers']), 251)
        self.assertTrue(check['feasible'])
        self.assertIsNone(pso_check)


if __name__ == '__main__': unittest.main()
