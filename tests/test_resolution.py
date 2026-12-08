from codepulse_core.engine import index
from codepulse_core.engine import index_report


def test_src_layout_and_public_package_reexports():
    files = {'src/pkg/__init__.py': 'from .api import run', 'src/pkg/api.py': 'def run(): return 1',
             'tests/test_api.py': 'import pkg\ndef test_run(): assert pkg.run()==1'}
    symbols, graph, _, _ = index(files)
    assert 'pkg.api.run' in symbols
    assert graph['tests.test_api.test_run'] == {'pkg.api.run'}


def test_constructor_instance_alias_and_module_alias():
    files = {'core.py': 'class Worker:\n def __init__(self): pass\n def run(self): return 1',
             'api.py': 'from core import Worker as W\ndef invoke():\n worker=W()\n return worker.run()'}
    _, graph, _, _ = index(files)
    assert graph['api.invoke'] == {'core.Worker.__init__', 'core.Worker.run'}


def test_receiver_attribute_and_super_resolution():
    files = {'a.py': 'class Base:\n def run(self): return 1\nclass Child(Base):\n def run(self): return super().run()\nclass Service:\n def __init__(self): self.worker=Child()\n def go(self): return self.worker.run()'}
    _, graph, _, _ = index(files)
    assert graph['a.Child.run'] == {'a.Base.run'}
    assert graph['a.Service.go'] == {'a.Child.run'}


def test_c3_order_and_parameter_shadowing():
    files = {'a.py': 'class A:\n def run(self): pass\nclass B(A): pass\nclass C(A):\n def run(self): pass\nclass D(B,C):\n def call(self): return self.run()\ndef caller(D): return D.run()'}
    _, graph, _, _ = index(files)
    assert graph['a.D.call'] == {'a.C.run'}
    assert not graph['a.caller']


def test_ambiguous_receiver_never_uses_bare_method_matching():
    files = {'a.py': 'class A:\n def run(self): pass\nclass B:\n def run(self): pass\ndef caller(flag):\n item=A()\n if flag: item=B()\n return item.run()'}
    _, graph, _, _ = index(files)
    assert not graph['a.caller']


def test_conditional_import_keeps_ambiguity():
    files = {'a.py': 'def run(): pass', 'b.py': 'def run(): pass',
             'entry.py': 'if flag:\n from a import run\nelse:\n from b import run\ndef caller(): return run()'}
    _, graph, _, _ = index(files)
    assert not graph['entry.caller']


def test_resolution_categories_reconcile_and_include_source():
    files = {'a.py': 'import missing\ndef f(callback, value):\n print(value)\n callback()\n missing.run()\n value.method()\n return unknown()'}
    _, _, _, unresolved, report = index_report(files)
    assert unresolved == 5
    assert report['total_calls'] == report['resolved_calls'] + unresolved
    assert report['categories'] == {'builtin': 1, 'external_dependency': 1, 'parameter_callable': 1,
                                     'parameter_receiver': 1, 'unbound_name': 1}
    assert all(item['file'] == 'a.py' and item['line'] >= 3 and item['call'] for item in report['unresolved_details'])


def test_comprehension_lambda_and_context_manager_are_not_guessed():
    files = {'a.py': 'def g(): return 1\nclass C:\n def run(self): pass\ndef caller(items):\n values=[g() for g in items]\n callback=lambda g: g()\n with C() as value:\n  value.run()\n return g()'}
    _, graph, _, _, report = index_report(files)
    assert graph['a.caller'] == {'a.g'}
    assert report['categories']['expression_binding'] == 2
    assert any(item['call'] == 'value.run' for item in report['unresolved_details'])
