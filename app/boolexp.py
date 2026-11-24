"""The game's BoolExp flags, evaluated as the game does: a GameDataList BoolExp is a small stack program of
[op, operand...] steps (operands are field hashes):
  0 h        push Bool h                    10 h       push BoolExp h (evaluated in turn)
  8 h i      push BoolArray h's element i
  12 h, 2 v  push: Enum h's value is v or comes after it (its values' order: the quest steps)
  1 h, 2 v   push: Enum h's value is v      11 h, 2 v  the same (seen twice in the game's data)
  3          and                            4          or                    5          not
The program's last value is the flag's."""


def evaluate(h, programs, sv, enum_values, depth=0):
    """programs: {hash: ops}; sv: the save (save.Save); enum_values: {enum hash: [value hashes in order]}."""
    ops = programs.get(h)
    if ops is None or depth > 16:
        return bool(sv.get('Bool', h))
    stack = []
    enum_field = None
    for op in ops:
        code = op[0]
        if code == 0:
            stack.append(bool(sv.get('Bool', op[1])))
        elif code == 10:
            stack.append(evaluate(op[1], programs, sv, enum_values, depth + 1))
        elif code == 8:
            arr = sv.get('BoolArray', op[1]) or []
            stack.append(bool(arr[op[2]]) if op[2] < len(arr) else False)
        elif code in (1, 11, 12):
            enum_field = (code, op[1])
        elif code == 2 and enum_field:
            kind, field = enum_field
            enum_field = None
            values = enum_values.get(field, [])
            cur = sv.get('Enum', field)
            if kind == 12:
                stack.append(cur in values and op[1] in values and values.index(cur) >= values.index(op[1]))
            else:
                stack.append(cur == op[1])
        elif code in (3, 4) and len(stack) >= 2:
            b, a = stack.pop(), stack.pop()
            stack.append((a and b) if code == 3 else (a or b))
        elif code == 5 and stack:
            stack.append(not stack.pop())
    return bool(stack[-1]) if stack else False
