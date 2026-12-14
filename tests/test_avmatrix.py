import time
import unittest
from unittest.mock import patch
from avmatrix import NetworkState, parse_selection, STALE_AFTER


def frame(cmd, value):
    data = bytes.fromhex('5a0b0000000002') + bytes((cmd, value))
    return data + bytes((sum(data) & 0xff, 0xdd))


class NetworkTest(unittest.TestCase):
    def test_parse_and_checksum(self):
        packet = frame(0x12, 1)
        self.assertEqual(parse_selection(packet), (0x12, 1))
        self.assertIsNone(parse_selection(packet[:-2] + b'\x00\xdd'))
        self.assertIsNone(parse_selection(packet + b'\x00'))
        self.assertIsNone(parse_selection(frame(0x11, 1)))

    def test_selection_stale_and_pattern(self):
        state = NetworkState()
        state.accept(frame(0x12, 1))
        self.assertEqual(state.get(1)['status'], 'offline')
        state.accept(frame(0x13, 2))
        self.assertEqual([state.get(i)['status'] for i in range(1, 5)], ['program', 'preview', 'idle', 'idle'])
        state.accept(frame(0x13, 1))
        self.assertEqual(state.get(1)['status'], 'program')
        state.accept(frame(0x12, 5))
        self.assertEqual(state.get(1)['status'], 'preview')
        state.accept(frame(0x12, 255))
        self.assertEqual(state.get(1)['status'], 'offline')
        state.accept(frame(0x12, 1))
        with patch('avmatrix.time.monotonic', return_value=time.monotonic() + STALE_AFTER + 1):
            self.assertEqual(state.get(1)['status'], 'offline')
        state.clear()
        self.assertEqual(state.get(1)['status'], 'offline')

if __name__ == '__main__':
    unittest.main()
