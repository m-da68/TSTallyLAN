import unittest
from gui_settings import validate

class GuiValidationTest(unittest.TestCase):
    def test_valid(self):
        self.assertEqual(validate(' 172.16.5.17 ', '8080', ''), ('172.16.5.17', 8080, ''))
        self.assertEqual(validate('172.16.5.17', '123', '172.16.5.10')[2], '172.16.5.10')

    def test_invalid(self):
        for ip, port, local in [('hello', '8080', ''), ('1.2.3.4', '0', ''), ('1.2.3.4', '65536', ''), ('1.2.3.4', '80', 'bad')]:
            with self.assertRaises(ValueError):
                validate(ip, port, local)

if __name__ == '__main__':
    unittest.main()
