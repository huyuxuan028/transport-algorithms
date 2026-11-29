import copy
import csv
import hashlib
import json
import tempfile
import unittest
from pathlib import Path

from import_pso_osm_days import FILES,convert_day,matrix
from solver import evaluate_costs,schedule,stop_limits
from test_solver import ready


class RoadImportTests(unittest.TestCase):
    def test_directed_road_values_and_raw_files_are_preserved(self):
        data = ready()
        data['model'].update(volume_buffer=.1,max_stops_per_trip=50,
                             min_stops_penalty_eur_per_customer=2000.)
        data['reference_transports'] = schedule([[[1]],[[2]],[[3,4]],[],[]],data)
        data['provenance'] = {}
        with tempfile.TemporaryDirectory() as temporary:
            source = Path(temporary)
            for name in FILES:
                (source/name).write_text('fixture',encoding='utf-8')
            params = dict(distance_source='road',day_start='08:00',hard_day_end='24:00',
                          instance=dict(name='day_5001',seed=5001))
            (source/'params.json').write_text(json.dumps(params),encoding='utf-8')
            for name in ('road_distance_km.csv','road_duration_min.csv'):
                with (source/name).open('w',encoding='utf-8',newline='') as stream:
                    writer = csv.writer(stream)
                    writer.writerow(['from_id',0,1,2,3,4])
                    for i in range(5):
                        writer.writerow([i]+[0 if i==j else (i+1)*.123456789+(j+1)*.012345678 for j in range(5)])
            before = {name:hashlib.sha256((source/name).read_bytes()).hexdigest() for name in FILES}
            def base_convert(path,**kwargs):
                self.assertTrue((path/'distances.csv').is_file())
                return copy.deepcopy(data),None,None
            result = convert_day(source,base_convert,'0'*40)
            self.assertEqual(result['distance_matrix_m'],matrix(source/'road_distance_km.csv',1000.))
            self.assertEqual(result['duration_matrix_s'],matrix(source/'road_duration_min.csv',60.))
            self.assertNotEqual(result['distance_matrix_m'][1][2],result['distance_matrix_m'][2][1])
            self.assertEqual(result['model']['time_horizon_minutes'],960)
            self.assertEqual(result['model']['min_stops_penalty_eur_per_customer'],500.)
            self.assertEqual(result['model']['volume_buffer'],.1)
            self.assertEqual(result['model']['max_stops_per_trip'],50)
            self.assertEqual(stop_limits(result),(1,50))
            self.assertEqual(evaluate_costs(result['reference_transports'],result['vehicles'],result)['penalty_eur'],13000.)
            self.assertIsNone(result['model']['last_delivery_by'])
            self.assertFalse(result['comparison_rule_alignment']['same_feasible_set'])
            self.assertEqual(before,{name:hashlib.sha256((source/name).read_bytes()).hexdigest() for name in FILES})

    def test_reordered_matrix_axes_are_rejected(self):
        with tempfile.TemporaryDirectory() as temporary:
            path = Path(temporary)/'matrix.csv'
            path.write_text('from_id,1,0\n0,1,0\n1,0,1\n',encoding='utf-8')
            with self.assertRaisesRegex(ValueError,'source order'):
                matrix(path,1000.)


if __name__=='__main__':
    unittest.main()
