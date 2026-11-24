"""A small SPIR-V decompiler for reading the game's shaders from a recomp frame dump (2026-11-16, docs/RESEARCH.md 'Autobuild':
the build picture's renderer). Input: spirv-dis output of a module spirv-opt -O has simplified (spirv-dis and spirv-opt
come with the Vulkan SDK's glslc tools); output: GLSL-like lines, values used once inlined, constant-buffer
reads named c<N>[i].xyzw, textures by their variable names (fp_t_tcb_<slot hex>), phis as phi(value@label, ...).

  spirv-opt -O sh_X.spv -o opt.spv && spirv-dis --no-header opt.spv > opt.txt && python spvdec.py opt.txt
"""
import re
import sys
from collections import Counter

BIN = {'OpFAdd': '+', 'OpFSub': '-', 'OpFMul': '*', 'OpFDiv': '/', 'OpIAdd': '+', 'OpISub': '-', 'OpIMul': '*',
       'OpFOrdLessThan': '<', 'OpFOrdGreaterThan': '>', 'OpFOrdLessThanEqual': '<=', 'OpFOrdGreaterThanEqual': '>=',
       'OpFOrdEqual': '==', 'OpFOrdNotEqual': '!=', 'OpFUnordLessThan': '<', 'OpFUnordGreaterThan': '>',
       'OpFUnordLessThanEqual': '<=', 'OpFUnordGreaterThanEqual': '>=', 'OpFUnordNotEqual': '!=', 'OpFUnordEqual': '==',
       'OpLogicalAnd': '&&', 'OpLogicalOr': '||', 'OpIEqual': '==', 'OpINotEqual': '!=', 'OpSLessThan': '<',
       'OpSGreaterThan': '>', 'OpULessThan': '<', 'OpUGreaterThan': '>', 'OpSLessThanEqual': '<=', 'OpSGreaterThanEqual': '>=',
       'OpBitwiseAnd': '&', 'OpBitwiseOr': '|', 'OpBitwiseXor': '^', 'OpShiftLeftLogical': '<<',
       'OpShiftRightLogical': '>>', 'OpShiftRightArithmetic': '>>', 'OpVectorTimesScalar': '*', 'OpMatrixTimesVector': '*',
       'OpLogicalEqual': '==', 'OpLogicalNotEqual': '!=', 'OpUMod': '%', 'OpSMod': '%', 'OpFMod': 'mod'}
SW = 'xyzw'


def main(path):
    lines = open(path).read().split('\n')
    names, consts, types, insts = {}, {}, {}, []
    for l in lines:
        m = re.match(r'\s*OpName (%\w+) "(.*)"', l)
        if m:
            names[m.group(1)] = m.group(2)
    for l in lines:
        m = re.match(r'\s*(%\w+) = (Op\w+)\s*(.*)', l)
        if m:
            res, op, rest = m.groups()
            args = rest.split()
            if op in ('OpConstant',):
                v = args[1]
                try:
                    f = float(v)
                    v = repr(round(f, 7)) if '.' in v or 'e' in v else v
                except ValueError:
                    pass
                consts[res] = v
            elif op == 'OpConstantTrue':
                consts[res] = 'true'
            elif op == 'OpConstantFalse':
                consts[res] = 'false'
            elif op == 'OpConstantComposite':
                consts[res] = 'vec(' + ', '.join(args[1:]) + ')'
            elif op.startswith('OpType'):
                types[res] = (op, args)
            else:
                insts.append((res, op, args))
        else:
            m = re.match(r'\s*(Op\w+)\s*(.*)', l)
            if m and m.group(1) in ('OpStore', 'OpBranch', 'OpBranchConditional', 'OpReturn', 'OpKill', 'OpSelectionMerge',
                                    'OpLoopMerge', 'OpSwitch', 'OpTerminateInvocation', 'OpDemoteToHelperInvocation'):
                insts.append((None, m.group(1), m.group(2).split()))
    for k, v in list(consts.items()):
        if v.startswith('vec('):
            consts[k] = 'vec(' + ', '.join(consts.get(a, a) for a in v[4:-1].split(', ')) + ')'
    uses = Counter()
    for res, op, args in insts:
        for a in args:
            if a.startswith('%'):
                uses[a] += 1
    expr = {}

    def nm(a):
        if a in consts:
            return consts[a]
        if a in expr:
            return expr[a]
        return names.get(a, a.lstrip('%'))

    out = []
    for res, op, args in insts:
        e = None
        if op == 'OpLabel':
            out.append(f'{res}:')
            continue
        if op == 'OpVariable' or op == 'OpFunction' or op == 'OpFunctionEnd':
            continue
        if op == 'OpAccessChain':
            base = nm(args[1])
            idx = [nm(a) for a in args[2:]]
            if len(idx) >= 3 and re.match(r'^(fp|vp)_c\d+$', base):
                e = f'{base[3:]}[{idx[1]}].{SW[int(idx[2])] if idx[2].isdigit() else idx[2]}'
            elif len(idx) == 2 and re.match(r'^(fp|vp)_c\d+$', base):
                e = f'{base[3:]}[{idx[1]}]'
            else:
                e = base + ''.join(f'[{i}]' for i in idx)
        elif op == 'OpLoad':
            e = nm(args[1])
        elif op in BIN:
            o = BIN[op]
            e = f'mod({nm(args[1])}, {nm(args[2])})' if o == 'mod' else f'({nm(args[1])} {o} {nm(args[2])})'
        elif op in ('OpFNegate', 'OpSNegate'):
            e = f'-{nm(args[1])}'
        elif op == 'OpLogicalNot':
            e = f'!{nm(args[1])}'
        elif op == 'OpExtInst':
            e = f'{args[2]}(' + ', '.join(nm(a) for a in args[3:]) + ')'
        elif op == 'OpDot':
            e = f'dot({nm(args[1])}, {nm(args[2])})'
        elif op == 'OpCompositeExtract':
            e = f'{nm(args[1])}.{SW[int(args[2])]}' if len(args) == 3 else f'{nm(args[1])}' + ''.join(f'[{a}]' for a in args[2:])
        elif op == 'OpCompositeConstruct':
            e = 'vec(' + ', '.join(nm(a) for a in args[1:]) + ')'
        elif op == 'OpVectorShuffle':
            a, b = nm(args[1]), nm(args[2])
            idx = [int(x) for x in args[3:]]
            n1 = 4
            for t, (top, targs) in types.items():
                pass
            e = f'shuffle({a}, {b}; ' + ','.join(str(i) for i in idx) + ')'
        elif op == 'OpSelect':
            e = f'({nm(args[1])} ? {nm(args[2])} : {nm(args[3])})'
        elif op in ('OpConvertFToS', 'OpConvertFToU', 'OpConvertSToF', 'OpConvertUToF', 'OpBitcast', 'OpUConvert',
                    'OpSConvert', 'OpFConvert', 'OpCopyObject'):
            e = f'{op[2:]}({nm(args[1])})'
        elif op in ('OpIsNan', 'OpIsInf', 'OpAny', 'OpAll', 'OpDPdx', 'OpDPdy', 'OpFwidth'):
            e = f'{op[2:]}({nm(args[1])})'
        elif op.startswith('OpImage'):
            e = f'{op[7:]}(' + ', '.join(nm(a) for a in args[1:]) + ')'
        elif op == 'OpSampledImage':
            e = nm(args[1])
        elif op == 'OpPhi':
            e = 'phi(' + ', '.join(nm(args[i]) + '@' + args[i + 1] for i in range(1, len(args), 2)) + ')'
        elif op == 'OpStore':
            out.append(f'  {nm(args[0])} = {nm(args[1])};')
            continue
        elif op == 'OpBranchConditional':
            out.append(f'  if {nm(args[0])} goto {args[1]} else {args[2]}')
            continue
        elif op == 'OpBranch':
            out.append(f'  goto {args[0]}')
            continue
        elif op in ('OpSelectionMerge', 'OpLoopMerge'):
            continue
        elif op in ('OpReturn', 'OpKill', 'OpTerminateInvocation'):
            out.append(f'  {op[2:].lower()}')
            continue
        else:
            e = f'{op[2:]}(' + ', '.join(nm(a) for a in args[1:]) + ')'
        if res is None:
            continue
        if uses[res] <= 1 and op not in ('OpPhi',) and len(e) < 400:
            expr[res] = e
        else:
            out.append(f'  {res.lstrip("%")} = {e};')
            expr[res] = res.lstrip('%')
    print('\n'.join(out))


main(sys.argv[1])
