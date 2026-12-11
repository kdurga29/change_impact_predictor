"""Bounded loopback Ollama transport shared by explanations, plans and candidates."""
import json
import os
import time
import http.client
import socket
import threading
import logging

logger = logging.getLogger('codepulse.inference')


class ModelUnavailable(RuntimeError):
    pass


def generate(prompt, *, schema=None, max_tokens=500, timeout=30, control=None, on_chunk=None):
    if not os.getenv('CODEPULSE_OLLAMA_MODEL'):
        raise ModelUnavailable('No local coding model is configured.')
    if len(prompt.encode()) > 100000 or not 1 <= max_tokens <= 4096 or not 1 <= timeout <= 180:
        raise ValueError('Local inference request exceeds its execution budget.')
    from codepulse.model_lifecycle import (MODEL_LOCK, ModelMemoryUnavailable,
                                          ollama_model_loaded, require_model_headroom)
    with MODEL_LOCK:
        profile = os.getenv('CODEPULSE_RUNTIME_PROFILE')
        if profile == 'light-ai':
            from codepulse.local_runtime import begin_ollama_activity
            begin_ollama_activity()
        try:
            if profile in {'light-ai', 'full-ai'}:
                # All phases share one lock: CodeBERT references are released
                # before Ollama loads Qwen, preventing overlapping model weights.
                from codepulse.retrieval import release_models
                release_models()
                loaded = ollama_model_loaded()
                try:
                    require_model_headroom('qwen', already_loaded=loaded)
                except ModelMemoryUnavailable as error:
                    raise ModelUnavailable(str(error)) from error
            else:
                loaded = False
            if profile == 'light-ai' and not loaded:
                from codepulse.local_runtime import ensure_ollama_service
                ensure_ollama_service()
            return _generate_locked(prompt, schema=schema, max_tokens=max_tokens,
                                    timeout=timeout, control=control, on_chunk=on_chunk)
        finally:
            if profile == 'light-ai':
                from codepulse.local_runtime import schedule_ollama_idle_stop
                schedule_ollama_idle_stop()


def _generate_locked(prompt, *, schema=None, max_tokens=500, timeout=30, control=None, on_chunk=None):
    model = os.getenv('CODEPULSE_OLLAMA_MODEL')
    if not model:
        raise ModelUnavailable('No local coding model is configured.')
    if len(prompt.encode()) > 100000 or not 1 <= max_tokens <= 4096 or not 1 <= timeout <= 180:
        raise ValueError('Local inference request exceeds its execution budget.')
    if control:
        timeout = min(timeout, control.remaining())
    light = os.getenv('CODEPULSE_RUNTIME_PROFILE') == 'light-ai'
    payload = {'model': model, 'prompt': prompt, 'stream': True, 'keep_alive': os.getenv('CODEPULSE_OLLAMA_KEEP_ALIVE','15s'),
               'options': {'num_predict': max_tokens, 'num_ctx': 4096,
                           'num_thread':1 if light else 4, 'temperature': 0}}
    if schema is not None:
        payload['format'] = schema
    started = time.monotonic()
    connection = http.client.HTTPConnection('127.0.0.1', 11434, timeout=timeout)
    finished = threading.Event()
    def interrupt():
        # Shut down the actual upstream socket, including during prompt loading.
        # Closing the browser alone must not leave CPU inference running.
        while not finished.wait(.1):
            if (control and (control.cancelled.is_set() or time.monotonic() >= control.deadline)) or time.monotonic()-started >= timeout:
                if connection.sock:
                    try:
                        connection.sock.shutdown(socket.SHUT_RDWR)
                    except OSError:
                        pass
                return
    watcher = threading.Thread(target=interrupt, daemon=True)
    watcher.start()
    response = None
    logger.info('ollama_start model=%s prompt_chars=%s budget=%s', model, len(prompt), timeout)
    try:
        # A fixed loopback connection never uses environment HTTP proxies or redirects.
        connection.request('POST', '/api/generate', json.dumps(payload).encode(), {'Content-Type':'application/json'})
        response = connection.getresponse()
        if response.status != 200:
            raise ModelUnavailable(f'Local model server returned HTTP {response.status}.')
        parts, size, result, first_token = [], 0, {}, None
        while True:
            if control:
                control.check()
            line = response.readline(600001)
            if control:
                control.check()
            if not line:
                break
            size += len(line)
            if size > 600000:
                raise ModelUnavailable('Local model response exceeds its output budget.')
            result = json.loads(line)
            if result.get('error'):
                raise ModelUnavailable('Local model server could not complete inference.')
            parts.append(result.get('response', ''))
            if result.get('response'):
                if first_token is None:
                    first_token = time.monotonic()-started
                if on_chunk:
                    on_chunk(''.join(parts))
            if result.get('done'):
                break
        if result.get('done') is not True:
            raise ModelUnavailable('The local model did not complete generation.')
        result['response'] = ''.join(parts)
        if control:
            control.check()
        logger.info('ollama_complete model=%s tokens=%s elapsed=%.3f', model, result.get('eval_count'), time.monotonic()-started)
    except (OSError, ValueError, KeyError, http.client.HTTPException) as error:
        if control:
            control.check()
        logger.warning('ollama_failed model=%s type=%s elapsed=%.3f', model, type(error).__name__, time.monotonic()-started)
        if time.monotonic()-started >= timeout-1:
            raise ModelUnavailable('Local model timed out. Try a shorter question or disable model-selected steps.') from error
        raise ModelUnavailable('Local inference failed. Check that Ollama is running and the configured model is installed.') from error
    finally:
        finished.set()
        if response is not None:
            response.close()
        connection.close()
        watcher.join(timeout=.3)
    return {'text': result['response'], 'model': model, 'provider': 'ollama',
            'elapsed_seconds': round(time.monotonic() - started, 3), 'verified': False,
            'generated_tokens': result.get('eval_count'), 'prompt_tokens':result.get('prompt_eval_count'),
            'load_seconds':result.get('load_duration',0)/1e9,
            'generation_seconds':result.get('eval_duration',0)/1e9,
            'prompt_seconds':result.get('prompt_eval_duration',0)/1e9,
            'first_token_seconds':round(first_token,3) if first_token is not None else None,
            'completion': 'token budget reached' if result.get('done_reason')=='length' else 'complete'}
