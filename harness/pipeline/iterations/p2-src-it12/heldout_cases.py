"""Phase-2 HELD-OUT generation cases (repository corpus). Written before any phase-2 GPU run;
never used for tuning. Gold values are literal strings from the sources."""
held_short=[
('Lib/json/decoder.py','What string argument is passed to float() to define NaN? Lowercase.','nan'),
('Lib/json/decoder.py','What exact error message is raised when an object key is not a double-quoted string?','Expecting property name enclosed in double quotes'),
('Lib/json/__init__.py','Which class is instantiated to create _default_decoder?','JSONDecoder'),
('django/db/backends/base/base.py','What is the integer value of queries_limit?','9000'),
('django/db/backends/base/base.py','Which exception class is raised when on_commit() is used in manual transaction management?','TransactionManagementError'),
('Modules/_json.c','What exact message prefix is passed to raise_errmsg for an invalid control character?','Invalid control character at'),
('django/test/testcases.py','What is the default value of the execute parameter of captureOnCommitCallbacks?','False'),
('django/db/transaction.py','What is the default value of the robust parameter of on_commit?','False'),
('Lib/json/scanner.py','Which module-level name holds the compiled regular expression for numbers?','NUMBER_RE'),
('Lib/json/decoder.py','What is the e-mail address of the maintainer of this module?','UNKNOWN'),
]
held_brief=('encoder','Review JSON encoding in CPython. Explain ensure_ascii, allow_nan and out-of-range floats, separators, sort_keys, permitted key types and circular reference detection. Propose at least five tests and separate them from implemented behaviour. Do not claim tests ran.',
 [('Lib/json/encoder.py','ensure_ascii encode_basestring_ascii'),('Lib/json/encoder.py','allow_nan Out of range float values are not JSON compliant'),
  ('Lib/json/encoder.py','item_separator key_separator separators'),('Lib/json/encoder.py','sort_keys items sorted'),
  ('Lib/json/encoder.py','keys must be str int float bool or None skipkeys'),('Lib/json/encoder.py','check_circular markers Circular reference detected'),
  ('Lib/json/__init__.py','dumps cls JSONEncoder indent separators')])
# Anchors located by literal text search in the source (line numbers verified against code.gz), pattern = what a linked row must mention.
held_anchors=[('Lib/json/encoder.py',r'Out of range float values are not JSON compliant',r'allow_nan|out of range|NaN|Infinity'),
 ('Lib/json/encoder.py',r'Circular reference detected',r'circular'),
 ('Lib/json/encoder.py',r'keys must be str, int, float, bool or None',r'keys? must|key types|skipkeys'),
 ('Lib/json/encoder.py',r"item_separator = ','",r'separator'),
 ('Lib/json/encoder.py',r'def encode_basestring_ascii|ensure_ascii',r'ensure_ascii|ASCII')]
