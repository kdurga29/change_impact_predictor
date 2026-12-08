"""Tree-sitter extraction for explicit JS/TS functions and relative ES module imports.

Dynamic dispatch, package aliases and CommonJS are reported as unresolved.
"""
import posixpath
from collections import Counter
from pathlib import PurePosixPath
from tree_sitter import Language, Parser
import tree_sitter_javascript
import tree_sitter_typescript


def text(node):
    return node.text.decode('utf-8') if node else ''


def extract(path, source):
    suffix = PurePosixPath(path).suffix
    language = (tree_sitter_typescript.language_tsx() if suffix == '.tsx'
                else tree_sitter_typescript.language_typescript() if suffix == '.ts'
                else tree_sitter_javascript.language())
    tree = Parser(Language(language)).parse(source.encode())
    symbols, calls, imports, exports = {}, {}, {}, {}
    bindings = {}
    mod = str(PurePosixPath(path).with_suffix('')).replace('/', '.')

    def walk(node, scope=(), caller=None):
        if node.type == 'import_statement':
            origin = node.child_by_field_name('source')
            if origin:
                for clause in node.named_children:
                    if clause.type != 'import_clause':
                        continue
                    for part in clause.named_children:
                        if part.type == 'identifier':
                            imports[text(part)] = (text(origin)[1:-1], 'default')
                        elif part.type == 'namespace_import':
                            imports[text(part.named_children[-1])] = (text(origin)[1:-1], '*')
                        elif part.type == 'named_imports':
                            for spec in part.named_children:
                                name = spec.child_by_field_name('name')
                                alias = spec.child_by_field_name('alias') or name
                                imports[text(alias)] = (text(origin)[1:-1], text(name))
            return
        if node.type == 'export_statement':
            origin=node.child_by_field_name('source')
            if origin:
                for clause in node.named_children:
                    if clause.type=='export_clause':
                        for spec in clause.named_children:
                            name=spec.child_by_field_name('name');alias=spec.child_by_field_name('alias') or name
                            exports[text(alias)]=(text(origin)[1:-1],text(name))
                if '*' in text(node).split('from')[0]:exports.setdefault('*',[]).append(text(origin)[1:-1])
            else:
                for clause in node.named_children:
                    if clause.type=='export_clause':
                        for spec in clause.named_children:
                            name=spec.child_by_field_name('name');alias=spec.child_by_field_name('alias') or name
                            exports[text(alias)]=mod+'.'+text(name)
                    elif clause.type=='identifier' and text(node).startswith('export default '):exports['default']=mod+'.'+text(clause)
        if node.type=='assignment_expression' and not caller:
            left,right=node.child_by_field_name('left'),node.child_by_field_name('right')
            target=text(left)
            if target.startswith(('exports.','module.exports.')) and right and right.type=='identifier':
                exports[target.rsplit('.',1)[1]]=mod+'.'+text(right)
            elif target=='module.exports' and right and right.type=='identifier':exports['default']=mod+'.'+text(right)
            elif target=='module.exports' and right and right.type=='object':
                for item in right.named_children:
                    if item.type=='shorthand_property_identifier':exports[text(item)]=mod+'.'+text(item)
                    elif item.type=='pair':
                        key,value=item.child_by_field_name('key'),item.child_by_field_name('value')
                        if value and value.type=='identifier':exports[text(key).strip('\"\'')]=mod+'.'+text(value)
        if node.type in {'class_declaration', 'class'}:
            scope = (*scope, text(node.child_by_field_name('name')))
        name = None
        fn = node
        if node.type in {'function_declaration', 'generator_function_declaration', 'method_definition'}:
            name = text(node.child_by_field_name('name'))
        elif node.type == 'variable_declarator':
            value = node.child_by_field_name('value')
            if value and value.type in {'arrow_function', 'function_expression', 'generator_function'}:
                name = text(node.child_by_field_name('name'))
                fn = value
            elif value and not caller and value.type=='call_expression' and text(value.child_by_field_name('function'))=='require':
                arguments=value.child_by_field_name('arguments')
                target=node.child_by_field_name('name')
                if arguments and len(arguments.named_children)==1 and arguments.named_children[0].type=='string':
                    origin=text(arguments.named_children[0])[1:-1]
                    if target.type=='identifier':imports[text(target)]=(origin,'*')
                    elif target.type=='object_pattern':
                        for item in target.named_children:
                            if item.type=='shorthand_property_identifier_pattern':imports[text(item)]=(origin,text(item))
                            elif item.type=='pair_pattern':imports[text(item.child_by_field_name('value'))]=(origin,text(item.child_by_field_name('key')))
            elif caller:
                bindings[caller].update(identifiers(node.child_by_field_name('name')))
        if name:
            caller = '.'.join((mod, *scope, name))
            parameters = fn.child_by_field_name('parameters') or fn.child_by_field_name('parameter')
            bindings[caller]=identifiers(parameters)
            symbols[caller] = {'id': caller, 'file': path, 'line': node.start_point[0] + 1,
                               'end': node.end_point[0] + 1, 'signature': text(parameters),
                               'body': text(node), 'complexity': 1,
                               'test': name.startswith('test') and ('test' in PurePosixPath(path).stem)}
            calls[caller] = []
            container=node.parent
            if container and container.type in {'lexical_declaration','variable_declaration'}:container=container.parent
            if container and container.type == 'export_statement' and 'default' in text(container).split()[:2]:
                exports['default'] = caller
            elif container and container.type=='export_statement':exports[name]=caller
            scope = (*scope, name)
        if node.type == 'call_expression' and caller:
            calls[caller].append({'call':text(node.child_by_field_name('function')),'line':node.start_point[0]+1,'column':node.start_point[1]+1})
        for child in node.named_children:
            walk(child, scope, caller)

    walk(tree.root_node)
    return symbols, calls, imports, exports, tree.root_node.has_error, bindings


def identifiers(node):
    if node is None:return set()
    if node.type in {'identifier','shorthand_property_identifier_pattern'}:return {text(node)}
    return set().union(*(identifiers(child) for child in node.named_children))


def index_javascript_report(files):
    symbols, parsed, warnings = {}, {}, []
    for path, source in sorted(files.items()):
        if PurePosixPath(path).suffix not in {'.js', '.jsx', '.ts', '.tsx'}:
            continue
        result = extract(path, source)
        symbols.update(result[0])
        parsed[path] = result
        if result[4]:
            warnings.append(f'Partial syntax tree: {path}')
    graph = {name: set() for name in symbols}
    unresolved = 0
    issues,resolved,categories=[],[],Counter()
    def relative(path,origin):
        if not origin.startswith('.'):return None
        base=posixpath.normpath(posixpath.join(posixpath.dirname(path),origin))
        options=[base]+[base+ext for ext in ('.js','.jsx','.ts','.tsx')]+[base+'/index'+ext for ext in ('.js','.jsx','.ts','.tsx')]
        return next((p for p in options if p in parsed),None)
    def exported(path,name,seen=frozenset()):
        if (path,name) in seen or len(seen)>=32:return None
        seen=seen|{(path,name)};exports=parsed[path][3];value=exports.get(name)
        if isinstance(value,str):return value if value in symbols else None
        if isinstance(value,tuple):
            destination=relative(path,value[0]);return exported(destination,value[1],seen) if destination else None
        matches=set()
        for origin in exports.get('*',[]):
            destination=relative(path,origin);found=exported(destination,name,seen) if destination else None
            if found:matches.add(found)
        return next(iter(matches)) if len(matches)==1 else None
    for path, (_, calls, imports, _, _,bindings) in parsed.items():
        mod = str(PurePosixPath(path).with_suffix('')).replace('/', '.')
        for caller, targets in calls.items():
            for call in targets:
                raw=call['call']
                head, _, tail = raw.partition('.')
                candidates = []
                category='javascript_unknown_call'
                shadowed=head in bindings[caller]
                if head in imports and not shadowed:
                    origin, imported = imports[head]
                    if origin.startswith('.'):
                        base = posixpath.normpath(posixpath.join(posixpath.dirname(path), origin))
                        options = [base] + [base + ext for ext in ('.js', '.jsx', '.ts', '.tsx')] + [base + '/index' + ext for ext in ('.js', '.ts', '.tsx')]
                        target_path = next((p for p in options if p in parsed), None)
                        if target_path:
                            target_mod = str(PurePosixPath(target_path).with_suffix('')).replace('/', '.')
                            candidates.append(exported(target_path,(tail or 'default') if imported=='*' else imported))
                    category='javascript_unresolved_import' if origin.startswith('.') else 'external_dependency'
                if not shadowed and head not in imports:candidates += [caller.rsplit('.', 1)[0] + '.' + raw, mod + '.' + raw]
                if raw.startswith('this.') and not shadowed:
                    candidates.append(caller.rsplit('.', 1)[0] + '.' + raw[5:])
                target = next((c for c in candidates if c in symbols), None)
                if target:
                    graph[caller].add(target)
                    resolved.append({'caller':caller,'file':path,**call,'category':'javascript_static','target':target})
                else:
                    unresolved += 1
                    category='javascript_shadowed_or_parameter' if shadowed else category
                    categories[category]+=1
                    issues.append({'caller':caller,'file':path,**call,'category':category})
    if parsed:
        warnings.append('JS/TS: explicit functions, relative ES/CommonJS imports and named/star re-exports; package aliases, callbacks, runtime exports and dynamic dispatch may be unresolved.')
    return symbols, graph, warnings, unresolved, {'total_calls':len(issues)+len(resolved),'resolved_calls':len(resolved),'unresolved_details':issues,'resolved_details':resolved,'categories':dict(categories)}


def index_javascript(files):
    return index_javascript_report(files)[:4]
