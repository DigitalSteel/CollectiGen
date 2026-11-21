from __future__ import annotations

from functools import lru_cache
import json
from pathlib import Path

import pytest

from core import training_reference_tokenizers as module
from core.training_tokenizer_files import TOKENIZER_FILES, canonical, files_identity, read_slot
from training_component_fixtures import tokenizer_blobs


@lru_cache(maxsize=2)
def reference_fixture(role):
    blobs = dict(tokenizer_blobs(role))
    vocab = json.loads(blobs['vocab.json'])
    previous_zero = next(name for name, value in vocab.items() if value == 0)
    vocab[previous_zero], vocab['!'] = vocab['!'], 0
    blobs['vocab.json'] = canonical(vocab)
    flags = {'lstrip': False, 'rstrip': False, 'single_word': False, 'normalized': True}
    names = {'bos_token': '<|startoftext|>', 'eos_token': '<|endoftext|>', 'unk_token': '<|endoftext|>'}
    special = {name: {'content': value, **flags} for name, value in names.items()}
    special['pad_token'] = '<|endoftext|>' if role == 1 else '!'
    config = {'tokenizer_class': 'CLIPTokenizer', 'errors': 'replace', 'model_max_length': 77,
              'add_prefix_space': False, 'clean_up_tokenization_spaces': True, 'do_lower_case': True,
              'pad_token': special['pad_token'],
              **{name: {'__type': 'AddedToken', **special[name]} for name in names}}
    # Retain noncanonical whitespace to catch accidentally reporting rewritten
    # metadata identities instead of the exact input byte identity.
    blobs['tokenizer_config.json'] = json.dumps(config, indent=2).encode('utf-8')
    blobs['special_tokens_map.json'] = json.dumps(special, indent=2).encode('utf-8')
    return blobs


@pytest.fixture
def resources(tmp_path):
    for role, name in enumerate(('tokenizer', 'tokenizer_2'), 1):
        folder = tmp_path / name
        folder.mkdir()
        for filename, raw in reference_fixture(role).items():
            (folder / filename).write_bytes(raw)
        (folder / 'tokenizer.json').write_bytes(b'not-authorized-for-reader')
        (folder / 'added_tokens.json').write_bytes(b'not-authorized-for-reader')
    return tmp_path


class AddedTokenDouble:
    def __init__(self, content, *, lstrip, rstrip, normalized, single_word):
        self.content = content
        self.lstrip, self.rstrip = lstrip, rstrip
        self.normalized, self.single_word = normalized, single_word

    def __str__(self):
        return self.content


def tokenizer_double(fault=None, root=None):
    class TokenizerDouble:
        instances = []

        @classmethod
        def from_pretrained(cls, *args, **kwargs):
            raise AssertionError('Metadata-driven loading is forbidden')

        def __init__(self, *, vocab_file, merges_file, **kwargs):
            assert set(kwargs) == {'bos_token', 'eos_token', 'unk_token', 'pad_token',
                'add_prefix_space', 'clean_up_tokenization_spaces', 'do_lower_case', 'errors', 'model_max_length'}
            assert all(isinstance(kwargs[name], AddedTokenDouble) for name in ('bos_token', 'eos_token', 'unk_token'))
            assert type(kwargs['pad_token']) is str
            self.init_kwargs = dict(kwargs)
            self.encoder = json.loads(Path(vocab_file).read_bytes())
            rows = Path(merges_file).read_text(encoding='utf-8').splitlines()[1:]
            self.bpe_ranks = {tuple(row.split()): rank for rank, row in enumerate(rows)}
            self.model_max_length = kwargs['model_max_length']
            self.errors = kwargs['errors']
            self.clean_up_tokenization_spaces = kwargs['clean_up_tokenization_spaces']
            self.special_tokens_map_extended = {key: kwargs[key] for key in ('bos_token', 'eos_token', 'unk_token', 'pad_token')}
            for key, token in self.special_tokens_map_extended.items():
                setattr(self, key + '_id', self.encoder[str(token)])
            self.vocab_size = len(self.encoder)
            self.instances.append(self)
            if fault == 'ids': self.pad_token_id = 12
            if fault == 'ids_bool': self.pad_token_id = False
            if fault == 'max': self.model_max_length = 78
            if fault == 'vocab': self.encoder['!'], self.encoder['?</w>'] = self.encoder['?</w>'], self.encoder['!']
            if fault == 'ranks': self.bpe_ranks[next(iter(self.bpe_ranks))] = 12
            if fault == 'flags': self.special_tokens_map_extended['bos_token'].normalized = False
            if fault == 'options': self.init_kwargs['add_prefix_space'] = True
            if fault == 'cleanup': self.clean_up_tokenization_spaces = False
            if fault == 'extra_special': self.special_tokens_map_extended['additional_special_tokens'] = ['unexpected']
            if fault == 'mutate_self': Path(vocab_file).write_bytes(Path(vocab_file).read_bytes() + b'\n')
            if fault == 'mutate_first_from_second' and len(self.instances) == 2:
                path = root / 'tokenizer' / 'special_tokens_map.json'
                path.write_bytes(path.read_bytes() + b'\n')

        def __len__(self):
            return len(self.encoder)

        def get_vocab(self):
            return dict(self.encoder)

    return TokenizerDouble


def test_explicit_construction_preserves_structured_tokens_original_bytes_and_role_padding(resources, monkeypatch):
    original_open = Path.open
    touched = []
    def named_reads_only(path, *args, **kwargs):
        if path.is_relative_to(resources):
            touched.append(path.name)
            assert path.name in dict(TOKENIZER_FILES)
            assert args[0] in ('r', 'rb') if args else True
        return original_open(path, *args, **kwargs)
    monkeypatch.setattr(Path, 'open', named_reads_only)
    tokenizers, report = module.load_reference_tokenizers(tokenizer_double(), AddedTokenDouble, resources)
    assert len(tokenizers) == 2
    assert (tokenizers[0].pad_token_id, tokenizers[1].pad_token_id) == (49407, 0)
    assert tokenizers[0].get_vocab() != tokenizers[1].get_vocab()
    assert report['profile'] == module.PROFILE
    assert report['kind'] == 'sdxl_reference_tokenizer_construction'
    assert report == json.loads(canonical(report))
    assert set(report) == {'schema_version', 'kind', 'profile', 'slots'}
    for role, row in enumerate(report['slots'], 1):
        assert row['role'] == role
        assert row['identity'] == files_identity(reference_fixture(role))
        assert row['vocabulary_size'] == 49408 and row['merge_count'] == 48894
        assert row['bos_token_id'] == 49406 and row['eos_token_id'] == row['unk_token_id'] == 49407
        assert row['pad_token_id'] == (49407 if role == 1 else 0)
        assert {entry['name'] for entry in row['files']} == set(dict(TOKENIZER_FILES))
        assert reference_fixture(role) == read_slot(resources / ('tokenizer' if role == 1 else 'tokenizer_2'))
    assert set(touched) == set(dict(TOKENIZER_FILES))
    assert str(resources) not in json.dumps(report)
    assert b'execution_ready' not in canonical(report)
    assert b'model_compatibility' not in canonical(report)


@pytest.mark.parametrize('fault', ['normalized', 'lstrip', 'rstrip', 'single_word', 'content', 'config_type',
                                  'map_type', 'scalar', 'pad', 'max', 'max_float', 'prefix', 'cleanup',
                                  'lower', 'errors', 'auto_map', 'decoder', 'unknown', 'missing'])
def test_unsupported_metadata_is_rejected_before_constructor(resources, fault):
    folder = resources / 'tokenizer_2'
    config = json.loads((folder / 'tokenizer_config.json').read_bytes())
    specials = json.loads((folder / 'special_tokens_map.json').read_bytes())
    if fault in {'normalized', 'lstrip', 'rstrip', 'single_word'}:
        config['bos_token'][fault] = not config['bos_token'][fault]
    elif fault == 'content': config['eos_token']['content'] = 'other'
    elif fault == 'config_type': del config['bos_token']['__type']
    elif fault == 'map_type': specials['bos_token']['__type'] = 'AddedToken'
    elif fault == 'scalar': config['bos_token'] = '<|startoftext|>'
    elif fault == 'pad': config['pad_token'] = '<|endoftext|>'
    elif fault == 'max': config['model_max_length'] = 78
    elif fault == 'max_float': config['model_max_length'] = 77.0
    elif fault == 'prefix': config['add_prefix_space'] = True
    elif fault == 'cleanup': config['clean_up_tokenization_spaces'] = False
    elif fault == 'lower': config['do_lower_case'] = False
    elif fault == 'errors': config['errors'] = 'ignore'
    elif fault == 'auto_map': config['auto_map'] = {'AutoTokenizer': 'unsafe.Dynamic'}
    elif fault == 'decoder': config['added_tokens_decoder'] = {}
    elif fault == 'unknown': config['tokenizer_file'] = 'tokenizer.json'
    else: del config['unk_token']
    (folder / 'tokenizer_config.json').write_bytes(canonical(config))
    (folder / 'special_tokens_map.json').write_bytes(canonical(specials))
    def no_constructor(**kwargs):
        raise AssertionError('Both slots must pass before construction')
    with pytest.raises(ValueError, match='configuration_unsupported'):
        module.load_reference_tokenizers(no_constructor, AddedTokenDouble, resources)


@pytest.mark.parametrize('fault', ['incomplete_vocab', 'gap', 'duplicate_id', 'wrong_bos', 'wrong_zero',
                                  'missing_merge', 'extra_merge', 'duplicate_merge', 'unknown_operand', 'future_operand', 'unreachable_result'])
def test_complete_vocabulary_and_merge_closure_rejects_structural_faults(fault):
    blobs = dict(reference_fixture(1))
    vocab = json.loads(blobs['vocab.json'])
    rows = blobs['merges.txt'].decode('utf-8').splitlines()
    if fault == 'incomplete_vocab': vocab.pop('!')
    elif fault == 'gap': vocab['!'] = 49408
    elif fault == 'duplicate_id': vocab['!'] = 1
    elif fault == 'wrong_bos': vocab['!'], vocab['<|startoftext|>'] = vocab['<|startoftext|>'], vocab['!']
    elif fault == 'wrong_zero': vocab['!'], vocab['?</w>'] = vocab['?</w>'], vocab['!']
    elif fault == 'missing_merge': rows.pop()
    elif fault == 'extra_merge': rows.append(rows[-1])
    elif fault == 'duplicate_merge': rows[2] = rows[1]
    elif fault == 'unknown_operand': rows[1] = 'unavailable token'
    elif fault == 'future_operand': rows[1] = ''.join(rows[1].split()) + ' !'
    else:
        number = vocab.pop(''.join(rows[1].split()))
        vocab['unreachable_replacement'] = number
    blobs['vocab.json'] = canonical(vocab)
    blobs['merges.txt'] = ('\n'.join(rows) + '\n').encode('utf-8')
    with pytest.raises(ValueError):
        module.inspect_reference_slot(blobs, 1)


@pytest.mark.parametrize('fault', ['ids', 'ids_bool', 'max', 'vocab', 'ranks', 'flags', 'options', 'cleanup', 'extra_special', 'mutate_self', 'mutate_first_from_second'])
def test_constructor_drift_and_changed_original_bytes_are_rejected(resources, fault):
    with pytest.raises(ValueError):
        module.load_reference_tokenizers(tokenizer_double(fault, resources), AddedTokenDouble, resources)


def test_added_token_implementation_cannot_ignore_normalization(resources):
    class IgnoredNormalization(AddedTokenDouble):
        def __init__(self, content, **kwargs):
            super().__init__(content, **kwargs)
            self.normalized = False
    with pytest.raises(ValueError, match='added_token_behavior_changed'):
        module.load_reference_tokenizers(tokenizer_double(), IgnoredNormalization, resources)


def test_duplicate_metadata_keys_and_unsupported_roles_are_rejected(resources):
    with pytest.raises(ValueError, match='role_invalid'):
        module.inspect_reference_slot(reference_fixture(1), True)
    path = resources / 'tokenizer' / 'tokenizer_config.json'
    raw = path.read_bytes()
    path.write_bytes(raw[:-1] + b',"errors":"replace"}')
    with pytest.raises(ValueError, match='duplicate_tokenizer_key'):
        module.load_reference_tokenizers(tokenizer_double(), AddedTokenDouble, resources)
