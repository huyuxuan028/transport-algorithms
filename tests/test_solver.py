import copy,itertools,json,math,unittest
from pathlib import Path
from solver import InfeasiblePartition,decode,evaluate_costs,make_fleet,repair_short_trips,route_m,schedule,solve,split_vehicle,stop_limits,validate_instance,validate_solution

ROOT=Path(__file__).resolve().parents[1]
def tiny():
    d=[[0,2,4,3,6],[2,0,2,3,5],[4,2,0,2,3],[3,3,2,0,4],[6,5,3,4,0]]
    return {'name':'tiny','distance_matrix_m':d,
        'vehicle_types':[{'id':'small','payload_kg':5,'volume_m3':5,'fuel_l_per_100km':5},
                         {'id':'medium','payload_kg':7,'volume_m3':7,'fuel_l_per_100km':8},
                         {'id':'large','payload_kg':10,'volume_m3':10,'fuel_l_per_100km':12}],
        'fleet_size':5,
        'customers':[{'id':i,'weight_kg':w,'volume_m3':v,'service_minutes':0,'items':[]} for i,(w,v) in enumerate([(0,0),(2,1),(3,3),(1,3),(4,2)])],
        'model':{'schedule_average_speed_kmh':30,'min_stops_penalty_eur_per_customer':2000.0},'reference_transports':[]}

def ready():
    x=tiny();x['vehicles']=make_fleet(x,[0,1,2,0,1]);return x

class Tests(unittest.TestCase):
    def test_workday_horizon_covers_all_trips_and_wages(self):
        x=ready()
        x['model'].update(time_horizon_minutes=960,min_stops_per_trip=1,max_stops_per_trip=2)
        x['duration_matrix_s']=[[0 if a==b else 1200 for b in range(5)] for a in range(5)]
        for customer in x['customers'][1:]:
            customer['service_minutes']=210
        trips=schedule([[[1,2],[3,4]],[],[],[],[]],x)
        validated=validate_solution(x,trips)
        self.assertEqual(validated['finish_minutes_by_vehicle'],[960,0,0,0,0])
        self.assertEqual(validated['cost']['wage_eur'],480)
        self.assertEqual(validated['cost']['overtime_hours'],8)
        genome=[[1,2,3,4],[0,0,0,0],[0,1,2,0,1]]
        self.assertEqual(decode(genome,x)['transports'],trips)
        x['customers'][4]['service_minutes']+=1
        trips=schedule([[[1,2],[3,4]],[],[],[],[]],x)
        x['reference_transports']=trips
        with self.assertRaisesRegex(ValueError,'time_horizon_minutes'):
            validate_solution(x,trips)
        with self.assertRaises(InfeasiblePartition):
            decode(genome,x)
        self.assertTrue(solve(x,seed=0,population=12,generations=5)['validation']['feasible'])
        x['model']['time_horizon_minutes']=1
        with self.assertRaisesRegex(InfeasiblePartition,'no horizon-feasible candidate'):
            solve(x,seed=0,population=4,generations=0)

    def test_split_matches_exhaustive_contiguous_partitions(self):
        x=ready();v=x['vehicles'][0]
        for order in itertools.permutations(range(1,5)):
            values=[]
            for cuts in itertools.product([0,1],repeat=3):
                groups=[];start=0
                for j,cut in enumerate(cuts,1):
                    if cut:groups.append(list(order[start:j]));start=j
                groups.append(list(order[start:]))
                if all(sum(x['customers'][i]['weight_kg'] for i in g)<=5 and sum(x['customers'][i]['volume_m3'] for i in g)<=5 for g in groups):
                    values.append(sum(route_m(g,x['distance_matrix_m']) for g in groups))
            output=split_vehicle(list(order),v,x)
            self.assertEqual(sum(route_m(g,x['distance_matrix_m']) for g in output),min(values))
    def test_allocation_is_indexed_by_customer_not_permutation_position(self):
        x=ready();out=decode([[3,1,4,2],[0,1,0,1],[0,1,2,0,1]],x)
        got={i:t['vehicle'] for t in out['transports'] for i in t['customers']}
        self.assertEqual(got,{1:0,2:1,3:0,4:1})
    def test_validator_rejects_coverage_overload_and_nan(self):
        x=ready();out=decode([[1,2,3,4],[0,0,0,0],[0,1,2,0,1]],x)
        for error in ['missing','overload','nan']:
            trips=copy.deepcopy(out['transports'])
            if error=='missing':trips=trips[1:]
            elif error=='overload':trips=schedule([[[1,2,3,4]],[],[],[],[]],x)
            else:trips[0]['finish_minutes']=float('nan')
            with self.assertRaises(ValueError):validate_solution(x,trips)
    def test_multi_trip_schedule_rejects_overlap(self):
        x=ready();trips=schedule([[[1,2],[3,4]],[],[],[],[]],x)
        self.assertTrue(validate_solution(x,trips)['feasible'])
        trips[1]['start_minutes']=0
        with self.assertRaises(ValueError):validate_solution(x,trips)
    def test_catalog_items_match_aggregated_customer_demands(self):
        x=json.loads((ROOT/'data/example.json').read_text())
        for c in x['customers'][1:]:
            self.assertAlmostEqual(c['weight_kg'],sum(i['weight_kg'] for i in c['items']))
            self.assertAlmostEqual(c['volume_m3'],sum(math.prod(i['dimensions_m']) for i in c['items']))
        self.assertTrue(validate_solution(x,x['reference_transports'])['feasible'])
    def test_search_is_feasible_and_elitist(self):
        x=ready();x['reference_transports']=schedule([[[1,2],[3,4]],[],[],[],[]],x)
        out=solve(x,0,12,8)
        self.assertTrue(out['validation']['feasible'])
        self.assertLessEqual(out['best']['fuel_litres'],out['history'][0]['objective'])
        self.assertEqual(len(out['best']['fleet']),5)
    def test_fleet_type_controls_capacity_and_fuel(self):
        x=ready();g=[[1,2,3,4],[0,0,0,0],[0,1,2,0,1]]
        a=decode(g,x);b=decode([g[0],g[1],[2,1,2,0,1]],x)
        self.assertGreater(b['fuel_litres'],a['fuel_litres'])
        self.assertEqual(validate_solution(x,b['transports'],b['fleet'])['fleet_type_ids'][0],'large')
        with self.assertRaises(ValueError):decode([[1,2,3,4],[0,0,0,0],[0,1]],x)
    def test_large_order_requires_a_compatible_type_after_fleet_evolution(self):
        x=ready();x['customers'][4]['volume_m3']=9
        x['reference_transports']=schedule([[[1,2],[3]],[],[[4]],[],[]],x)
        out=solve(x,seed=7,population=12,generations=8)
        self.assertEqual(len(out['best']['fleet']),5)
        self.assertIn('large',out['validation']['fleet_type_ids'])
        self.assertTrue(out['validation']['feasible'])

    def test_wage_without_overtime_and_with_overtime(self):
        x=ready();vehicles=x['vehicles']
        trips_regular=[{'vehicle':0,'customers':[1,2],'start_minutes':0,'finish_minutes':360,'distance_km':100,'fuel_litres':10}]
        c_reg=evaluate_costs(trips_regular,vehicles,x)
        self.assertAlmostEqual(c_reg['wage_eur'],120.0);self.assertAlmostEqual(c_reg['overtime_hours'],0.0)
        trips_ot=[{'vehicle':0,'customers':[1,2],'start_minutes':0,'finish_minutes':600,'distance_km':100,'fuel_litres':10}]
        c_ot=evaluate_costs(trips_ot,vehicles,x)
        self.assertAlmostEqual(c_ot['wage_eur'],240.0);self.assertAlmostEqual(c_ot['overtime_hours'],2.0)
    def test_maintenance_cost_scaling(self):
        x=ready();vehicles=x['vehicles']
        trips=[{'vehicle':0,'customers':[1],'start_minutes':0,'finish_minutes':60,'distance_km':1000,'fuel_litres':10}]
        c=evaluate_costs(trips,vehicles,x)
        self.assertAlmostEqual(c['maintenance_eur'],80.0)
    def test_solver_repair_respects_instance_volume_buffer(self):
        x=ready();x['model']['volume_buffer']=0.10
        x['customers'][1]['volume_m3']=4.6
        x['vehicles']=make_fleet(x,[2,2,2,2,2])
        x['reference_transports']=schedule([[[1],[2],[3],[4]],[],[],[],[]],x)
        allowed=validate_instance(x)
        self.assertNotIn(0,allowed[1])
        out=solve(x,seed=3,population=8,generations=2)
        self.assertTrue(out['validation']['feasible'])
        self.assertGreaterEqual(out['best']['fleet'][out['best']['genome'][1][0]]['volume_m3'],4.6/0.9)

    def test_schema_v3_repair_respects_buffer_for_near_capacity_order(self):
        # The fixture uses benchmark order 29, which exceeds the buffered Caddy capacity.
        x=json.loads((ROOT/'data/schema_v3_buffer_case.json').read_text())
        self.assertEqual(x['schema_version'],3)
        allowed=validate_instance(x)
        self.assertNotIn(0,allowed[1]);self.assertIn(1,allowed[1])
        out=solve(x,seed=0,population=8,generations=0)
        self.assertTrue(out['validation']['feasible'])

    def test_instance_cost_parameters_and_explicit_overrides(self):
        x=ready();x['model'].update({'fuel_price_eur_per_l':1.60,'overtime_multiplier':3.0,
            'shift_hours':6.0,'min_stops_per_trip':3,'max_stops_per_trip':1})
        trips=[{'vehicle':0,'customers':[1,2],'start_minutes':0,'finish_minutes':600,'distance_km':100,'fuel_litres':10}]
        cost=evaluate_costs(trips,x['vehicles'],x)
        self.assertAlmostEqual(cost['fuel_eur'],16.0)
        self.assertAlmostEqual(cost['wage_eur'],360.0)
        self.assertAlmostEqual(cost['overtime_hours'],4.0)
        self.assertEqual(cost['trips_below_min'],1);self.assertEqual(cost['trips_above_max'],1)
        overridden=evaluate_costs(trips,x['vehicles'],x,{'fuel_price':2.0,'overtime_mult':4.0,
            'shift_h':8.0,'min_stops':1,'max_stops':3})
        self.assertAlmostEqual(overridden['fuel_eur'],20.0)
        self.assertAlmostEqual(overridden['wage_eur'],320.0)
        self.assertEqual(overridden['trips_below_min'],0);self.assertEqual(overridden['trips_above_max'],0)

    def test_volume_buffer_reduces_usable_capacity(self):
        x=ready();v={'payload_kg':10,'volume_m3':10,'fuel_l_per_100km':5}
        x['customers'][1]['volume_m3']=9.5;x['customers'][2]['volume_m3']=0.1
        self.assertEqual(len(split_vehicle([1],v,x,volume_buffer=0.0)),1)
        with self.assertRaises(ValueError):split_vehicle([1],v,x,volume_buffer=0.10)
    def test_trip_size_audit_counts(self):
        x=ready();vehicles=x['vehicles']
        trips=[{'vehicle':0,'customers':[1,2],'start_minutes':0,'finish_minutes':60,'distance_km':10,'fuel_litres':1}]
        c=evaluate_costs(trips,vehicles,x)
        self.assertEqual(c['trips_below_min'],1);self.assertEqual(c['trips_above_max'],0)

    def test_min_stop_penalty_is_configured_and_included_in_total(self):
        x=ready();x['model'].update({'min_stops_per_trip':10,'min_stops_penalty_eur_per_customer':2000.0})
        trips=[{'vehicle':0,'customers':[1,2,3,4,5,6,7,8],'start_minutes':0,'finish_minutes':120,'distance_km':40,'fuel_litres':2},
               {'vehicle':0,'customers':list(range(1,11)),'start_minutes':120,'finish_minutes':300,'distance_km':60,'fuel_litres':3},
               {'vehicle':0,'customers':[1,2,3,4,5,6,7],'start_minutes':300,'finish_minutes':420,'distance_km':35,'fuel_litres':2}]
        c=evaluate_costs(trips,x['vehicles'],x)
        self.assertEqual(c['trips_below_min'],2)
        self.assertAlmostEqual(c['penalty_eur'],10000.0)
        self.assertAlmostEqual(c['total_eur'],c['real_cost_eur']+c['penalty_eur'])
        self.assertEqual(evaluate_costs(trips[:1],x['vehicles'],x)['penalty_eur'],4000.0)

    def test_missing_min_stop_penalty_defaults_to_zero(self):
        x=ready();x['model'].pop('min_stops_penalty_eur_per_customer')
        trips=[{'vehicle':0,'customers':[1,2],'start_minutes':0,'finish_minutes':60,'distance_km':10,'fuel_litres':1}]
        c=evaluate_costs(trips,x['vehicles'],x)
        self.assertEqual(c['penalty_eur'],0.0)
        self.assertEqual(c['total_eur'],c['real_cost_eur'])

    def test_soft_mode_keeps_the_maximum_hard(self):
        x=ready();x['model'].update({'min_stops_per_trip':1,'max_stops_per_trip':2})
        self.assertEqual(stop_limits(x),(1,2))
        self.assertTrue(all(len(t)<=2 for t in split_vehicle([1,2,3,4],x['vehicles'][2],x)))
        with self.assertRaises(ValueError):validate_solution(x,schedule([[[1,2,3]],[],[],[],[]],x))

    def test_soft_split_prefers_fewer_customers_below_minimum_over_metres(self):
        x=ready();x['model'].update({'min_stops_per_trip':2,'max_stops_per_trip':50})
        x['distance_matrix_m'][3][4]=x['distance_matrix_m'][4][3]=6
        trips=split_vehicle([1,2,3,4],x['vehicles'][1],x)   # medium: [1,2,3]+[4] is 21 m, [1,2]+[3,4] is 23 m
        self.assertEqual(trips,[[1,2],[3,4]])
        x['model']['stop_count_mode']='hard';x['model']['min_stops_per_trip']=1
        self.assertEqual(split_vehicle([1,2,3,4],x['vehicles'][1],x),[[1,2,3],[4]])

    def test_repair_moves_a_short_trip_into_a_trip_with_room_or_leaves_it(self):
        x=ready();x['model'].update({'min_stops_per_trip':2,'max_stops_per_trip':3})
        groups=repair_short_trips([[[1]],[],[[2,3]],[],[]],x,x['vehicles'],0.0)
        self.assertEqual(groups,[[],[],[[1,2,3]],[],[]])
        x['model']['max_stops_per_trip']=2
        self.assertEqual(repair_short_trips([[[1]],[],[[2,3]],[],[]],x,x['vehicles'],0.0),[[[1]],[],[[2,3]],[],[]])
        out=decode([[1,2,3,4],[0,2,2,1,0][:4],[0,1,2,0,1]],x)
        self.assertTrue(validate_solution(x,out['transports'])['feasible'])
        self.assertEqual(out['genome'][1],[t['vehicle'] for i in range(1,5) for t in out['transports'] if i in t['customers']])

    def test_fixed_fleet_benchmark_cannot_change_the_vehicle_mix(self):
        x=json.loads((ROOT/'data/benchmark_250.json').read_text())
        self.assertFalse(x['model']['fleet_mix_is_decision'])
        self.assertTrue(validate_solution(x,x['reference_transports'])['feasible'])
        out=solve(x,seed=0,population=8,generations=2,objective='cost')
        self.assertEqual(out['best']['fleet'],x['vehicles'])
        self.assertEqual(out['validation']['fleet_type_ids'],
                         ['caddy','sprinter','sprinter','man','man'])
        bad_types=out['best']['genome'][2][:];bad_types[0]=2
        with self.assertRaisesRegex(ValueError,'fixed fleet'):
            decode([out['best']['genome'][0],out['best']['genome'][1],bad_types],x)
        with self.assertRaisesRegex(ValueError,'fixed fleet'):
            validate_solution(x,out['best']['transports'],make_fleet(x,bad_types))

    def test_schedule_and_validator_use_each_vehicle_speed(self):
        x=ready();x['vehicles'][0]['speed_kmh']=15
        trips=schedule([[[1,2],[3,4]],[],[],[],[]],x)
        self.assertTrue(validate_solution(x,trips)['feasible'])
        self.assertAlmostEqual(trips[0]['finish_minutes'],
            route_m([1,2],x['distance_matrix_m'])/1000/15*60)
        wrong=copy.deepcopy(trips);wrong[0]['finish_minutes']+=1
        with self.assertRaisesRegex(ValueError,'Wrong trip duration'):
            validate_solution(x,wrong)

    def test_fixed_fleet_flag_freezes_vehicle_types(self):
        x=ready();x['reference_transports']=schedule([[[1,2],[3,4]],[],[],[],[]],x)
        x['model']['fleet_mix_is_decision']=False
        out=solve(x,0,12,6)
        self.assertEqual(out['validation']['fleet_type_ids'],[v['type_id'] for v in x['vehicles']])
        x['model']['fleet_mix_is_decision']=True
        self.assertTrue(solve(x,0,12,6)['validation']['feasible'])

if __name__=='__main__':unittest.main()

