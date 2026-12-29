import unittest
import papers
from build import merge

class TopicTests(unittest.TestCase):
    def record(self,title,abstract=''):
        return dict(title=title,doi='https://doi.org/10.1234/test',publication_date='2026-12-26',
                    primary_location={'source':{'issn':['1536-1233']}},
                    abstract_inverted_index={word:[i] for i,word in enumerate(abstract.split())})

    def test_topics(self):
        for title in ['Single satellite task allocation','Satellite scheduling without prior knowledge',
                      'Mission planning for dense satellite constellations',
                      'Prediction-Based Task Offloading for Ultra-Dense LEO Satellite Edge Computing',
                      'Task-driven distributed cooperative allocation in LEO constellations',
                      'Multisatellite on-orbit task scheduling','多星座卫星观测任务分配']:
            with self.subTest(title=title):
                self.assertTrue(papers.rank([self.record(title)],set()))
        self.assertTrue(papers.rank([self.record('An integrated scheduling framework','Satellite task assignment')],set()))
        for title in ['Reinforcement learning for cloud task scheduling','Satellite attitude control by MAPPO',
                      'Hardware-in-the-loop simulation of satellite cameras','Industrial task assignment']:
            self.assertFalse(papers.rank([self.record(title)],set()))

    def test_method_not_required(self):
        results=[papers.rank([self.record('Satellite task assignment '+method)],set())[0]
                 for method in ['','by auction','with MAPPO','by geometric decomposition']]
        self.assertEqual(len({item['score'] for item in results}),1)
        review={results[0]['doi']:['skip','','']}
        prev={'journals':papers.C['journals']}
        merged=merge(results,prev,review,'2026-12-29')
        self.assertEqual(len(merged),1)
        self.assertEqual(merged[0]['first'],'2026-12-29')
        self.assertFalse(merged[0]['backfill'])
        again=merge(results,dict(prev,papers=merged),review,'2026-12-30')
        self.assertEqual(again[0]['first'],'2026-12-29')
