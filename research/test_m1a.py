#!/usr/bin/env python3
"""M1a tests: minimal TypeTable, typed Place (root.field), and overlaps().

Run:
    python research/test_m1a.py
"""
import pathlib
import sys
import unittest

HERE = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

import heimdall_l1 as h  # noqa: E402


SRC = '''
struct Shape {
    int32 id;
    virtual void update();
};
struct Square : Shape {
    int32 side;
    const int32 k;
    void update() override { this.reset(); }
    void reset() { this.side = 0; }
    int32 area() const { return this.side; }
};
struct Rect { int32 w; int32 h; };
void grow(Rect& r, const Rect& cr, int32* p) {
    int32& w = r.w;
    const int32& h = r.h;
}
'''


def parse(src):
    return h.Parser(h.lex(src)).parse_program()


def find_struct(prog, name):
    return next(d for d in prog if d['k'] == 'struct' and d['name'] == name)


def find_method(prog, struct_name, method_name):
    st = find_struct(prog, struct_name)
    return next(m for m in st['members']
                if m['k'] == 'method' and m['name'] == method_name)


def find_func(prog, name):
    return next(d for d in prog if d['k'] == 'func' and d['name'] == name)


def this_field(name):
    return {'k': 'field', 'base': {'k': 'this', 'line': 1, 'col': 1},
            'name': name, 'line': 1, 'col': 1}


class ParserConstRefTests(unittest.TestCase):
    def test_params_keep_const_and_reference(self):
        prog = parse(SRC)
        grow = find_func(prog, 'grow')
        self.assertEqual([p['name'] for p in grow['params']], ['r', 'cr', 'p'])
        self.assertEqual([p['type'] for p in grow['params']],
                         ['Rect&', 'const Rect&', 'int32*'])
        self.assertTrue(h.is_ref('Rect&'))
        self.assertTrue(h.is_mut_ref('Rect&'))
        self.assertTrue(h.is_ref('const Rect&'))
        self.assertFalse(h.is_mut_ref('const Rect&'))
        self.assertTrue(h.is_ref('int32*'))
        self.assertFalse(h.is_mut_ref('int32*'))

    def test_const_local_is_a_type_not_a_name(self):
        prog = parse('void f() { const int32& x = y; }')
        st = find_func(prog, 'f')['body'][0]
        self.assertEqual(st['k'], 'vardecl')
        self.assertEqual(st['name'], 'x')
        self.assertEqual(st['type'], 'const int32&')
        self.assertFalse(h.is_mut_ref(st['type']))

    def test_method_const_qualifier_is_preserved(self):
        prog = parse(SRC)
        self.assertTrue(find_method(prog, 'Square', 'area')['const'])
        self.assertFalse(find_method(prog, 'Square', 'reset')['const'])

    def test_trailing_const_normalizes_to_prefix(self):
        prog = parse('void f(int32 const& x) { }')
        self.assertEqual(find_func(prog, 'f')['params'][0]['type'], 'const int32&')


class TypeTableTests(unittest.TestCase):
    def setUp(self):
        self.tt = h.TypeTable(parse(SRC))

    def test_structs_and_base(self):
        self.assertEqual(sorted(self.tt.structs), ['Rect', 'Shape', 'Square'])
        self.assertEqual(self.tt.structs['Square']['base'], 'Shape')
        self.assertEqual(self.tt.base_chain('Square'), ['Square', 'Shape'])
        self.assertEqual(self.tt.cycles, [])

    def test_fields_include_inherited_and_const(self):
        fields = self.tt.fields_of('Square')
        self.assertEqual(sorted(fields), ['id', 'k', 'side'])
        self.assertEqual(fields['side']['type'], 'int32')
        self.assertFalse(fields['side']['const'])
        self.assertEqual(fields['k']['type'], 'const int32')
        self.assertTrue(fields['k']['const'])
        self.assertEqual(self.tt.field('Square', 'id')['type'], 'int32')
        self.assertIsNone(self.tt.field('Square', 'missing'))

    def test_methods_include_const_flag_and_params(self):
        tt = h.TypeTable(parse(
            'struct Shape { virtual void update(); };'
            'struct Square : Shape {'
            '  int32 side;'
            '  void reset() { this.side = 0; }'
            '  int32 area() const { return this.side; }'
            '};'
            'struct Store { void put(const Rect& r, Rect& out); };'))
        self.assertEqual(len(tt.method('Square', 'area', want_const=True)), 1)
        self.assertEqual(tt.method('Square', 'area', want_const=True)[0]['type'], 'int32')
        self.assertEqual(tt.method('Square', 'area', want_const=False), [])
        self.assertEqual(tt.method('Square', 'reset')[0]['const'], False)
        self.assertTrue(tt.method('Square', 'update'))  # inherited
        put = tt.method('Store', 'put')[0]
        self.assertEqual([p['type'] for p in put['params']], ['const Rect&', 'Rect&'])

    def test_resolve_fields_follows_field_types(self):
        tt = h.TypeTable(parse(
            'struct Inner { int32 v; };'
            'struct Outer { Inner in; };'))
        f = tt.resolve_fields('Outer', ['in', 'v'])
        self.assertIsNotNone(f)
        self.assertEqual(f['type'], 'int32')
        self.assertIsNone(tt.resolve_fields('Outer', ['in', 'missing']))

    def test_inheritance_cycle_is_recorded_and_safe(self):
        tt = h.TypeTable(parse('struct A : B { int32 a; }; struct B : A { int32 b; };'))
        self.assertTrue(tt.cycles)
        self.assertEqual(sorted(tt.base_chain('A')), ['A', 'B'])
        self.assertIn('a', tt.fields_of('A'))
        self.assertIn('b', tt.fields_of('A'))


class PlaceOverlapTests(unittest.TestCase):
    def setUp(self):
        self.r = h.Place('local', 'r')
        self.rw = self.r.extended(('field', 'w'))
        self.rh = self.r.extended(('field', 'h'))
        self.rwl = self.rw.extended(('field', 'len'))
        self.ri = self.r.extended(('index',))
        self.this = h.Place('this', 'this')
        self.side = self.this.extended(('field', 'side'))

    def test_prefix_and_sibling_overlaps(self):
        self.assertTrue(h.overlaps(self.r, self.rw))
        self.assertTrue(h.overlaps(self.rw, self.r))
        self.assertTrue(h.overlaps(self.rw, self.rw))
        self.assertTrue(h.overlaps(self.rw, self.rwl))
        self.assertTrue(h.overlaps(self.rwl, self.rw))
        self.assertFalse(h.overlaps(self.rw, self.rh))
        self.assertFalse(h.overlaps(self.rh, self.rwl))
        self.assertFalse(h.overlaps(self.rw, self.side))
        self.assertFalse(h.overlaps(self.rh, self.ri))
        self.assertTrue(h.overlaps(self.r, self.ri))
        self.assertTrue(h.overlaps(self.ri, self.ri))
        self.assertFalse(h.overlaps(None, self.rw))
        self.assertFalse(h.overlaps(self.rw, None))

    def test_different_roots_are_disjoint(self):
        other = h.Place('local', 'q').extended(('field', 'w'))
        self.assertFalse(h.overlaps(self.rw, other))

    def test_strict_inner(self):
        self.assertTrue(h.strict_inner(self.rw, self.r))
        self.assertFalse(h.strict_inner(self.r, self.rw))
        self.assertFalse(h.strict_inner(self.rw, self.rw))
        self.assertFalse(h.strict_inner(self.rh, self.rw))

    def test_render(self):
        self.assertEqual(h.render(self.rw), 'r.w')
        self.assertEqual(h.render(self.rwl), 'r.w.len')
        self.assertEqual(h.render(self.ri), 'r[..]')
        self.assertEqual(h.render(self.side), 'this.side')

    def test_place_equality_ignores_resolved_type(self):
        a = h.Place('local', 'r', (('field', 'w'),), root_type='Rect', type='int32')
        b = h.Place('local', 'r', (('field', 'w'),), root_type='Other', type='float')
        self.assertEqual(a, b)
        self.assertEqual(h.overlaps(a, b), True)


class CheckerPlaceTests(unittest.TestCase):
    def test_grow_resolves_field_places_from_type_table(self):
        prog = parse(SRC)
        chk = h.Checker(prog)
        chk.collect()
        chk.check_func(find_func(prog, 'grow'))
        self.assertEqual(chk.diags, [])
        by_render = {h.render(l['place']): l for l in chk.loans}
        self.assertEqual(h.render(chk.loans[0]['place']), 'r')
        self.assertEqual(chk.loans[0]['place'].root_type, 'Rect')
        self.assertIn('r.w', by_render)
        self.assertIn('r.h', by_render)
        self.assertEqual(by_render['r.w']['place'].root_type, 'Rect')
        self.assertEqual(by_render['r.w']['place'].type, 'int32')
        self.assertEqual(by_render['r.w']['place'].segs, (('field', 'w'),))
        self.assertFalse(h.overlaps(by_render['r.w']['place'],
                                    by_render['r.h']['place']))

    def test_const_method_this_loan_and_this_field_resolution(self):
        prog = parse(SRC)
        chk = h.Checker(prog)
        chk.collect()

        chk.check_func(find_method(prog, 'Square', 'reset'), self_type='Square')
        self.assertEqual(chk.loans[0]['kind'], 'this')
        self.assertTrue(chk.loans[0]['mut'])
        self.assertEqual(chk.loans[0]['place'].root_kind, 'this')
        self.assertEqual(chk.loans[0]['place'].root_type, 'Square')
        chk.env = {'this': {'type': 'Square'}}
        chk.this_type = 'Square'
        p = chk.resolve_place(this_field('side'))
        self.assertEqual(p.root_kind, 'this')
        self.assertEqual(p.root_type, 'Square')
        self.assertEqual(p.segs, (('field', 'side'),))
        self.assertEqual(p.type, 'int32')

        chk.check_func(find_method(prog, 'Square', 'area'), self_type='Square')
        self.assertFalse(chk.loans[0]['mut'])
        chk.env = {}
        chk.this_type = 'Square'
        inherited = chk.resolve_place(this_field('id'))
        self.assertEqual(inherited.type, 'int32')
        const_field = chk.resolve_place(this_field('k'))
        self.assertEqual(const_field.type, 'const int32')
        unknown = chk.resolve_place(this_field('nope'))
        self.assertIsNone(unknown.type)
        self.assertEqual(unknown.segs, (('field', 'nope'),))


if __name__ == '__main__':
    unittest.main(verbosity=2)
