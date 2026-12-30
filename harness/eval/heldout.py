"""Held-out retrieval/generation cases written for phase 2, not used for tuning.
Gold = first line in the file matching the regex (located by text search, independent of the code index)."""
# NOTE: this first set was inspected once during development -> reported as phase-2 DEV set.
DEV2_RETRIEVAL=[
 # mixed 1M corpus
 ('mixed','Lib/concurrent/futures/thread.py','_python_exit shutdown global lock threads queue',r'def _python_exit'),
 ('mixed','Lib/concurrent/futures/thread.py','submit RuntimeError cannot schedule new futures after shutdown',r'cannot schedule new futures after shutdown'),
 ('mixed','Lib/concurrent/futures/thread.py','_adjust_thread_count idle semaphore num_threads',r'def _adjust_thread_count'),
 ('mixed','Lib/functools.py','total_ordering must define at least one ordering operation',r'must define at least one ordering operation'),
 ('mixed','Lib/functools.py','cached_property cannot be used without calling __set_name__',r'Cannot use cached_property instance without calling __set_name__'),
 ('mixed','Lib/functools.py','reduce of empty iterable with no initial value TypeError',r'reduce\(\) of empty iterable with no initial value'),
 ('mixed','Lib/functools.py','cmp_to_key class K __lt__ mycmp',r'def cmp_to_key'),
 ('mixed','django/core/cache/backends/base.py','validate_key memcache_key_warnings CacheKeyWarning',r'def validate_key'),
 ('mixed','django/core/cache/backends/base.py','incr_version delta ValueError key not found',r'def incr_version'),
 ('mixed','django/core/cache/backends/locmem.py','incr ValueError key not found pickle loads',r'def incr'),
 ('mixed','django/db/transaction.py','mark_for_rollback_on_error needs_rollback in_atomic_block',r'def mark_for_rollback_on_error'),
 ('mixed','django/db/transaction.py','durable atomic block cannot be nested within another atomic block',r'A durable atomic block cannot be nested'),
 # repository 1M corpus
 ('repo','Lib/json/__init__.py','loads TypeError the JSON object must be str bytes or bytearray',r'the JSON object must be str, bytes or bytearray'),
 ('repo','Lib/json/__init__.py','detect_encoding BOM utf-32 utf-16 utf-8-sig',r'def detect_encoding'),
 ('repo','Lib/json/decoder.py','JSONArray Expecting comma delimiter value',r'def JSONArray'),
 ('repo','Lib/json/decoder.py','_decode_uXXXX Invalid \\uXXXX escape',r'def _decode_uXXXX'),
 ('repo','Modules/_json.c','raise_errmsg JSONDecodeError msg end',r'^raise_errmsg\(const char.*\)$'),
 ('repo','Modules/_json.c','_build_rval_index_tuple rval idx tuple',r'^_build_rval_index_tuple\(PyObject.*\{$'),
 ('repo','django/db/transaction.py','Atomic __exit__ connection.closed_in_transaction rollback savepoint',r'def __exit__'),
 ('repo','django/db/transaction.py','non_atomic_requests _non_atomic_requests view',r'def _non_atomic_requests'),
]
HELDOUT_RETRIEVAL=DEV2_RETRIEVAL

# Fresh held-out set, written after DEV2 tuning and evaluated only once at the end.
HELDOUT2_RETRIEVAL=[
 ('mixed','Lib/functools.py','partial __new__ the first argument must be callable',r'the first argument must be callable'),
 ('mixed','Lib/functools.py','singledispatch register invalid first argument to register',r'Invalid first argument to `register\(\)`'),
 ('mixed','Lib/functools.py','lru_cache maxsize negative treated as 0 typed',r'def lru_cache'),
 ('mixed','Lib/functools.py','_c3_merge Inconsistent hierarchy RuntimeError',r'Inconsistent hierarchy'),
 ('mixed','Lib/concurrent/futures/thread.py','_WorkItem run set_running_or_notify_cancel exception',r'set_running_or_notify_cancel'),
 ('mixed','Lib/concurrent/futures/thread.py','ThreadPoolExecutor initializer is not a callable TypeError',r'initializer must be a callable'),
 ('mixed','django/core/cache/backends/base.py','get_backend_timeout DEFAULT_TIMEOUT None forever',r'def get_backend_timeout'),
 ('mixed','django/core/cache/backends/locmem.py','_has_expired expire_info time',r'def _has_expired'),
 ('mixed','django/db/transaction.py','savepoint_rollback sid using connection',r'def savepoint_rollback'),
 ('repo','Lib/json/decoder.py','JSONDecodeError __init__ lineno colno pos',r'def __init__\(self, msg, doc, pos\)'),
 ('repo','Lib/json/decoder.py','py_scanstring Unterminated string starting at',r'Unterminated string starting at'),
 ('repo','Lib/json/__init__.py','dump fp write chunks iterencode',r'^def dump\('),
 ('repo','Modules/_json.c','scanstring_unicode Invalid control character strict',r'Invalid control character at'),
 ('repo','Modules/_json.c','py_scanstring PyArg_ParseTuple end strict',r'^py_scanstring\(PyObject'),
 ('repo','django/db/transaction.py','get_rollback needs_rollback connection',r'def get_rollback'),
 ('repo','django/db/transaction.py','Atomic __enter__ durable _ensure_durability',r'def __enter__'),
]
