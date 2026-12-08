"""Разбор и вычисление выражений учебного конфигурационного языка."""

import json
import operator

from lark import Lark, UnexpectedInput
from lark.visitors import Interpreter


PARSER = Lark.open(
    "grammar.lark",
    rel_to=__file__,
    parser="lalr",
    propagate_positions=True,
    maybe_placeholders=False,
)
OPERATIONS = {"+": operator.add, "-": operator.sub, "*": operator.mul}
FUNCTION_ARITIES = {"pow": 2, "print": 1}


class TranslationError(ValueError):
    """Ошибка синтаксиса или вычисления входной программы."""


def error_at(position, message):
    """Добавить координату ошибки из разбора Lark."""
    return TranslationError(
        f"Строка {position.line}, столбец {position.column}: {message}"
    )


class Evaluator(Interpreter):
    """Вычислять дерево в исходном порядке и собирать вывод print."""

    def __init__(self):
        self.constants = {}
        self.messages = []

    def start(self, tree):
        """Собрать значения верхнего уровня для одного документа JSON."""
        values = []
        for child in tree.children:
            value = self.visit(child)
            if child.data != "declaration":
                values.append(value)
        if not values:
            return None
        if len(values) == 1:
            return values[0]
        return values

    def declaration(self, tree):
        """Вычислить и сохранить новую константу."""
        name, value = tree.children
        if name in self.constants:
            raise error_at(name, f"константа {name!r} уже объявлена")
        self.constants[name] = self.visit(value)

    def integer(self, tree):
        """Преобразовать десятичный литерал."""
        token = tree.children[0]
        try:
            return int(token)
        except ValueError as exc:
            raise error_at(token, "слишком длинное целое число") from exc

    def string(self, tree):
        """Декодировать строку с экранированием JSON."""
        token = tree.children[0]
        try:
            value = json.loads(token)
            value.encode("utf-8")
        except ValueError as exc:
            raise error_at(token, "некорректная строка") from exc
        return value

    def array(self, tree):
        """Вычислить элементы массива в исходном порядке."""
        return self.visit_children(tree)

    def reference(self, tree):
        """Подставить значение ранее объявленной константы."""
        return self.lookup(tree.children[0])

    def lookup(self, name):
        """Найти константу по токену имени."""
        if name not in self.constants:
            raise error_at(name, f"неизвестная константа {name!r}")
        return self.constants[name]

    def binary(self, tree):
        """Выполнить сложение, вычитание или умножение целых чисел."""
        symbol, *operands = tree.children
        left, right = self.integers(tree, operands)
        return OPERATIONS[symbol](left, right)

    def named_expression(self, tree):
        """Распознать ссылку на константу или вызов функции."""
        name, *operands = tree.children
        if not operands:
            return self.lookup(name)
        arity = FUNCTION_ARITIES.get(name)
        if arity is None:
            raise error_at(name, f"неизвестная функция {name!r}")
        if len(operands) != arity:
            raise error_at(name, f"{name} ожидает аргументов: {arity}")
        if name == "print":
            return self.display(operands[0])
        return self.power(tree, operands)

    def power(self, tree, operands):
        """Возвести целое число в неотрицательную целую степень."""
        base, exponent = self.integers(tree, operands)
        if exponent < 0:
            raise error_at(tree.meta, "pow требует неотрицательную степень")
        return pow(base, exponent)

    def display(self, operand):
        """Подготовить строку для stdout и вернуть исходное значение."""
        value = self.visit(operand)
        if isinstance(value, str):
            message = value
        else:
            message = json.dumps(value, ensure_ascii=False)
        self.messages.append(message)
        return value

    def integers(self, tree, operands):
        """Проверить типы операндов числовой операции."""
        values = [self.visit(operand) for operand in operands]
        if not all(isinstance(value, int) for value in values):
            raise error_at(tree.meta, "операция принимает только целые числа")
        return values


def translate(source):
    """Вернуть значение JSON и строки, подготовленные функцией print."""
    try:
        tree = PARSER.parse(source)
    except UnexpectedInput as exc:
        position = exc
        if getattr(getattr(exc, "token", None), "type", None) == "$END":
            line = source.count("\n") + 1
            column = len(source.rsplit("\n", 1)[-1]) + 1
            end_message = f"Строка {line}, столбец {column}: неожиданный конец"
            raise TranslationError(end_message) from exc
        context = exc.get_context(source).rstrip()
        raise error_at(position, f"синтаксическая ошибка\n{context}") from exc
    evaluator = Evaluator()
    return evaluator.visit(tree), evaluator.messages
