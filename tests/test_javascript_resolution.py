from codepulse_core.engine import index_report


def test_commonjs_named_destructured_and_namespace_imports_resolve():
    files={'math.js':'function add(a,b){return a+b;} exports.add=add;',
           'use.js':"const {add:sum}=require('./math'); const lib=require('./math'); function total(){return sum(1,2)+lib.add(2,3);}"}
    symbols,graph,_,_,_=index_report(files)
    assert graph['use.total']=={'math.add'}


def test_typescript_reexports_follow_aliases_and_do_not_loop():
    files={'math.ts':'export function add(a:number,b:number){return a+b;}',
           'barrel.ts':"export {add as sum} from './math'; export * from './cycle';",
           'cycle.ts':"export * from './barrel';",
           'use.ts':"import {sum} from './barrel'; export function total(){return sum(1,2);}"}
    assert index_report(files)[1]['use.total']=={'math.add'}


def test_javascript_unknown_calls_have_actual_source_locations():
    _,_,_,unresolved,report=index_report({'a.js':'function callUnknown(service){\n return service.send();\n}'})
    assert unresolved==1
    detail=report['unresolved_details'][0]
    assert detail['caller']=='a.callUnknown' and detail['file']=='a.js' and detail['line']==2
    assert detail['call']=='service.send'


def test_javascript_parameter_shadowing_cannot_invent_import_edges():
    files={'math.js':'export function add(a,b){return a+b;}',
           'use.js':"import {add} from './math'; function caller(add){return add(1,2);}"}
    assert not index_report(files)[1]['use.caller']
