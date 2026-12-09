import unittest

from lookout.control.policy import plan
from lookout.control.traffic import REPLAY_LIMIT, Traffic
from lookout.protocol.models import InputError, PathRequest
from lookout.protocol.records import study
from tools.replay import initial


class TestTraffic(unittest.TestCase):
    def setUp(self):
        self.study = study(initial('study', {'east': [8]}))
        self.traffic = Traffic(self.study, plan(self.study))
        self.features = (1, 2, -1, 0)

    def test_replay_keeps_actual_receipt(self):
        # TRAP-41: a late retransmission cannot be evaluated with a new model.
        result = self.traffic.route(PathRequest('east', 'r1', self.features))
        self.assertEqual((result['model'], result['score'], result['prediction']), ('shadow', -6, 0))
        self.assertEqual(self.traffic.apply({'east'}), ['east'])
        replay = self.traffic.route(PathRequest('east', 'r1', self.features))
        self.assertEqual(replay, dict(result, replayed=True))
        later = self.traffic.route(PathRequest('east', 'r2', self.features))
        self.assertEqual((later['model'], later['score'], later['prediction']), ('production', 0, 1))
        self.assertEqual(self.traffic.state()['requests']['east'], {'shadow': 1, 'production': 1, 'flagged': 1})

    def test_bad_token_reuse_atomic(self):
        self.traffic.route(PathRequest('east', 'r1', self.features))
        prior = self.traffic.state()
        with self.assertRaisesRegex(InputError, 'token-reuse'):
            self.traffic.route(PathRequest('east', 'r1', (0, 0, 0, 0)))
        self.assertEqual(self.traffic.state(), prior)
        with self.assertRaisesRegex(InputError, 'slice'):
            self.traffic.route(PathRequest('other', 'r2', self.features))
        self.assertEqual(self.traffic.state(), prior)

    def test_route_replay_bound(self):
        for index in range(REPLAY_LIMIT + 1):
            self.traffic.route(PathRequest('east', f'r{index}', self.features))
        self.assertEqual(len(self.traffic.replies), REPLAY_LIMIT)
        self.assertTrue(self.traffic.route(PathRequest('east', 'r1', self.features))['replayed'])
        self.assertFalse(self.traffic.route(PathRequest('east', 'r0', self.features))['replayed'])
        self.assertEqual(self.traffic.state()['requests']['east']['shadow'], REPLAY_LIMIT + 2)

    def test_pauses_are_idempotent(self):
        self.assertEqual(self.traffic.apply({'east'}), ['east'])
        self.assertEqual(self.traffic.apply({'east'}), [])
        self.assertEqual(self.traffic.apply(set()), [])
        self.assertEqual(self.traffic.state()['stopped'], ['east'])
