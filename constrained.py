# V5 grammar processor
import json
import math

import regex


def _grammar(operations):
    names = tuple(operations)
    if not names or not all(isinstance(name, str) for name in names):
        raise ValueError('expected operation names')
    op = '(?:' + '|'.join(regex.escape(json.dumps(name)) for name in names) + ')'
    string = r'"(?:[^"\\\x00-\x1f]|\\(?:["\\/bfnrt]|u[0-9a-fA-F]{4}))*"'
    number = r'-?(?:0|[1-9][0-9]*)(?:\.[0-9]+)?(?:[eE][+-]?[0-9]+)?'
    ws = r'[ \t\r\n]*'
    comma = ws + ',' + ws
    colon = ws + ':' + ws

    def array(item):
        return rf'\[{ws}(?:{item}(?:{comma}{item})*{ws})?\]'

    scalar = rf'(?:{number}|{string}|true|false)'
    item = scalar
    for _ in range(2):
        item = rf'(?:{scalar}|{array(item)})'
    return regex.compile(ws + r'\{' + ws + '"op"' + colon + op + comma +
                         '"args"' + colon + array(item) + comma +
                         '"trace"' + colon + array(string) + ws + r'\}' + ws)


def processor(tokenizer, prompt_length, operations):
    """Keep only the highest-scoring legal continuation for greedy decoding."""
    import torch
    grammar = _grammar(operations)
    eos = tokenizer.eos_token_id
    special = set(getattr(tokenizer, 'all_special_ids', ())) | {eos}

    def decode(ids):
        return tokenizer.decode(ids, skip_special_tokens=False, clean_up_tokenization_spaces=False)

    def process(input_ids, scores):
        if input_ids.shape[0] != 1 or scores.shape[0] != 1 or not 0 <= prompt_length <= input_ids.shape[1]:
            raise ValueError('expected one sequence including the prompt')
        ids = input_ids[0, prompt_length:].tolist()
        text = decode(ids) if ids else ''
        match = grammar.fullmatch(text, partial=True)
        if not match or special.intersection(ids):
            raise ValueError('invalid JSON prefix')
        out = torch.full_like(scores, -torch.inf)
        if not match.partial:
            if eos is None or not 0 <= eos < scores.shape[1]:
                raise ValueError('missing EOS')
            out[0, eos] = 0
            return out

        # Widen only on misses. Tied top-k results need not have stable order.
        checked = set()
        limit = min(2048, scores.shape[1])
        k = min(16, limit)
        while k:
            values, indices = scores[0].topk(k)
            for value, token in zip(values.tolist(), indices.tolist()):
                if value == -math.inf:
                    raise ValueError('no legal continuation')
                if token in checked or token in special or not math.isfinite(value):
                    continue
                checked.add(token)
                # Decode in context: a standalone piece may lose its leading space.
                try:
                    candidate = decode(ids + [token])
                except (IndexError, KeyError, OverflowError):  # padded logits
                    continue
                if (candidate != text and candidate.startswith(text) and
                        grammar.fullmatch(candidate, partial=True)):
                    out[0, token] = value
                    return out
            if k == limit:
                break
            k = min(k * 4, limit)
        raise ValueError('no legal continuation')

    return process
