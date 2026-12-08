"""Проверки синтаксиса, вычислений и командной строки."""

import json
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
import unittest


ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from translator import TranslationError, translate


class TranslatorTests(unittest.TestCase):
    def test_signed_integers_strings_and_nested_arrays(self):
        value, log = translate(r'<< +12, -7, 0, "Ёлка\n\"да\"", << <<>> >> >>')
        self.assertEqual(value, [12, -7, 0, 'Ёлка\n"да"', [[]]])
        self.assertEqual(log, [])

    def test_constants_and_nested_prefix_operations(self):
        program = """
        var base := 3
        var subtraction := ^(- base 1)
        var label := "готово"
        var array := << ^(label), ^(base) >>
        << ^(array), ^(+ ^(* base subtraction) ^(pow base 2)) >>
        """
        self.assertEqual(translate(program), ([["готово", 3], 15], []))

    def test_print_evaluates_and_returns_its_argument(self):
        program = 'var count := ^(print 2) << ^(print "да"), ^(count) >>'
        self.assertEqual(translate(program), (["да", 2], ["2", "да"]))

    def test_function_name_can_be_used_as_a_constant(self):
        self.assertEqual(translate("var pow := 7 ^(pow)"), (7, []))

    def test_multiple_results_form_one_array(self):
        self.assertEqual(translate('1 "да" << 2 >>'), ([1, "да", [2]], []))

    def test_program_with_only_declarations_has_null_result(self):
        self.assertEqual(translate("var unused := 42"), (None, []))

    def test_invalid_syntax_reports_source_position(self):
        invalid = (
            '<< 1, >>', '<< 1 2 >>', '<< 1, << 2 >>',
            'var Wrong := 3', 'varname := 3', 'var x 3',
            '1x', '"незакрытая', r'"\q"', '^(+ 1)', '^(+ 1 2 3)',
        )
        for program in invalid:
            with self.subTest(program=program):
                with self.assertRaisesRegex(TranslationError, r"Строка 1"):
                    translate(program)

    def test_syntax_error_on_second_line(self):
        with self.assertRaisesRegex(TranslationError, "Строка 2, столбец 7"):
            translate("var a := 1\n<< 1, >>")

    def test_invalid_constant_evaluation(self):
        invalid = {
            '^(+ absent 1)': "неизвестная константа",
            'var a := 1 var a := 2': "уже объявлена",
            '^(+ "текст" 1)': "только целые",
            '^(pow 2 -1)': "неотрицательную степень",
            '^(pow 2)': "ожидает аргументов",
            '^(print 1 2)': "ожидает аргументов",
            '^(other 1)': "неизвестная функция",
        }
        for program, error in invalid.items():
            with self.subTest(program=program):
                with self.assertRaisesRegex(TranslationError, error):
                    translate(program)


class CliTests(unittest.TestCase):
    def run_cli(self, source, *args):
        return subprocess.run(
            [sys.executable, str(ROOT / "src" / "cli.py"), *map(str, args)],
            input=source.encode("utf-8"),
            capture_output=True,
            check=False,
        )

    def test_examples_write_json_to_file(self):
        examples = (
            ("weather", ["North station", [-4, 3], 1], ""),
            ("warehouse", ["Warehouse A", 36, 9, "Inventory ready"],
             "Inventory ready"),
        )
        with TemporaryDirectory() as temporary:
            output = Path(temporary) / "output with spaces.json"
            for name, expected, stdout in examples:
                with self.subTest(name=name):
                    source = ROOT / "examples" / f"{name}.cfg"
                    program = source.read_text("utf-8")
                    result = self.run_cli(program, "-o", output)
                    self.assertEqual(result.returncode, 0, result.stderr)
                    content = json.loads(output.read_text("utf-8"))
                    self.assertEqual(content, expected)
                    self.assertEqual(result.stdout.decode().strip(), stdout)

    def test_evaluation_error_keeps_existing_output_and_discards_print(self):
        with TemporaryDirectory() as temporary:
            output = Path(temporary) / "existing.json"
            output.write_text("123\n", encoding="utf-8")
            result = self.run_cli('^(print 1) ^(missing)', "--output", output)
            self.assertEqual(result.returncode, 1)
            self.assertEqual(result.stdout, b"")
            self.assertIn("неизвестная константа", result.stderr.decode())
            self.assertEqual(output.read_text("utf-8"), "123\n")

    def test_missing_output_flag_is_usage_error(self):
        result = self.run_cli("1")
        self.assertEqual(result.returncode, 2)
        self.assertIn(b"--output", result.stderr)


if __name__ == "__main__":
    unittest.main()
