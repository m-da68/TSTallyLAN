import unittest
from server import State

class StateTest(unittest.TestCase):
    def test_valid_and_priority(self):
        state = State()
        self.assertEqual(state.get(1, True)['status'], 'offline')
        self.assertTrue(state.set_line('TALLY,0111,0011\r\n'))
        self.assertEqual(state.get(1, True)['status'], 'program')
        self.assertEqual(state.get(2, True)['status'], 'preview')
        self.assertEqual(state.get(3, True)['status'], 'idle')
        self.assertEqual(state.get(3, False)['status'], 'program')

    def test_invalid_does_not_refresh(self):
        state = State()
        for line in ('TALLY,000,1111', 'TALLY,0000,111x', 'oops', 'TALLY,0000,1111,0'):
            self.assertFalse(state.set_line(line))
        self.assertEqual(state.get(1, True)['status'], 'offline')

if __name__ == '__main__':
    unittest.main()
