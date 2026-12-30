paths=['alice.txt','pretzel.txt','array.txt','rfc8259.txt','Lib/concurrent/futures/thread.py','Lib/functools.py','django/core/cache/backends/base.py','django/core/cache/backends/locmem.py','django/db/transaction.py']
cases=[
(0,'What was the exact label on the empty jar of marmalade Alice took from the shelf? Preserve capitals.','ORANGE MARMALADE'),
(0,'Which animals served as the live mallets on the croquet ground? Give the plural noun.','flamingoes'),
(0,'What food did the three little sisters live on according to the Dormouse? Lowercase noun.','treacle'),
(0,'What are the names of the three little sisters in the Dormouse story? Give the exact comma-separated phrase with and.','Elsie, Lacie, and Tillie'),
(0,'What is the mobile telephone number of the Queen of Hearts?','UNKNOWN'),
(1,'How many years from the Effective Date until the initial term shall expire? Copy the spelled number, parenthetical digits and unit.','twenty (20) years'),
(1,'In the governing law clause, which Commonwealth governs except to the extent governed by the U.S. Trademark Act? Give the state name only.','Pennsylvania'),
(1,'What understatement threshold makes Franchisee bear the cost of the audit? Copy the spelled percentage and parenthetical percentage.','two percent (2%)'),
(2,'What is the Effective Date of the LICENSE, DEVELOPMENT AND COMMERCIALIZATION AGREEMENT? Give month day, year.','May 31, 2017'),
(2,'Under 18.3 Governing Law, which US state governs? State name only.','New York'),
(2,'What exact numeric percentage of underpayment shifts inspection expenses under Section 7.4? If redacted answer UNKNOWN.','UNKNOWN'),
(4,'What numeric cap applies to default max_workers when ThreadPoolExecutor uses os.cpu_count()?','32'),
(4,'What exception class is raised if max_workers is less than or equal to zero?','ValueError'),
(5,'What is the default numeric maxsize in the lru_cache function definition?','128'),
(6,'Which integer is the default CULL_FREQUENCY for BaseCache?','3'),
(7,'Which collection class is instantiated by _caches.setdefault(name, ...) in LocMemCache?','OrderedDict'),
(8,'What exception class is raised when a durable atomic block is illegally nested?','RuntimeError'),
(3,'Which character encoding MUST be used for JSON text exchanged between systems outside a closed ecosystem?','UTF-8'),
(3,'What is the exact capitalized requirement keyword for the names within an object being unique?','SHOULD'),
(3,'What Unicode code point in parentheses represents the byte order mark? Omit parentheses.','U+FEFF'),
(3,'Which non-number value listed beside Infinity is not permitted?','NaN')]
from retrieval import Corpus
briefs=[
('contract','Write a review memo comparing the two contracts. Explain timing, who pays, thresholds, conditions, governing law, and what cannot be known. Distinguish the two forms of notice and the two audit regimes. Describe the assignment exception. Do not supply legal advice.',
[(1,'Successor Franchise written notice election twelve months expiration'),(1,'term shall expire Effective Date twenty years'),(1,'nonrenewal longer notice applicable law'),(1,'audit discloses understatement net revenues attorneys'),(1,'Lanham Act conflict laws governed'),(2,'Section 7.4 inspection underpayment Auditor costs'),(2,'18.3 Governing Law'),(2,'assign acquiring party assumes obligations substantially assets')]),
('code','Write an engineering review explaining how the thread pool chooses its default, handles invalid arguments and initializer failure. Then trace cache defaults, ordering on reads, insertion, eviction and the zero frequency edge case across Django files. Include test scenarios that distinguish paths. Separate proposed tests from implemented behavior.',
[(4,'max_workers min cpu_count ValueError'),(4,'_initializer_failed work_item BrokenThreadPool'),(4,'submit broken shutdown'),(6,'MAX_ENTRIES CULL_FREQUENCY options'),(7,'_cull popitem clear expire_info'),(7,'get move_to_end last lock'),(7,'_set max_entries move_to_end')]),
('tech','Produce an interoperability review for a JSON parser and generator. Distinguish normative strength, potential behavior differences, machine limits, and design at least six concrete positive or negative tests. Cover duplicate names, ordering, numbers, encoding, byte order marks and parser extensions.',
[(3,'names unique unpredictable duplicate implementations'),(3,'object member ordering visible'),(3,'Infinity NaN permitted'),(3,'binary64 interoperability integers precision'),(3,'UTF-8 byte order mark U+FEFF'),(3,'parser accept extensions limits'),(3,'generator strictly conform')]),
('general','Write a close reading of how ordinary objects and games become unreliable in Alice. Follow the fall, the tea party and the croquet game. Make each episode concrete. Contrast the three scenes, clearly marking interpretation and avoiding invented quotations.',
[(0,'shelf jar marmalade empty'),(0,'Latitude Longitude fall'),(0,'Dormouse treacle well sisters'),(0,'Elsie Lacie Tillie'),(0,'live hedgehogs flamingoes soldiers'),(0,'croquet mallet neck head'),(0,'off heads Queen croquet')])]
reviews=[
('cpython','Review JSON parsing in CPython across Python and C implementations. Trace decode versus raw_decode, starting whitespace, invalid input and trailing data, non-finite constants, the role of strict, and how to reject nonstandard values. Include a matrix of at least six proposed tests. Distinguish tests you propose from existing tests. No claims of executing code.',
[(0,'raw_decode decode Extra data JSONDecodeError'),(0,'strict control characters parse_constant'),(11,'_scan_once NaN Infinity parse_constant'),(1,'_parse_constant next_idx_ptr Infinity'),(1,'strict control character scanstring_unicode'),(6,'raw_decode test_decode'),(7,'loads cls parse_constant'),(2,'infinite NaN parse_constant')]),
('django','Review Django transaction callbacks. Trace registration, nested successful savepoints and rollback, manual transaction management, robust versus default failures and callback order. Include how to test this in TestCase. Identify existing regression tests and propose a new test matrix. Do not claim tests ran.',
[(3,'on_commit robust get_connection'),(4,'on_commit atomic savepoint_ids autocommit TransactionManagementError'),(4,'savepoint_rollback run_on_commit sid'),(4,'run_and_clear_commit_hooks robust logger'),(17,'test_discards_hooks_from_rolled_back_savepoint'),(17,'test_robust_transaction'),(10,'captureOnCommitCallbacks execute callbacks robust'),(3,'savepoint_ids append needs_rollback')])]
