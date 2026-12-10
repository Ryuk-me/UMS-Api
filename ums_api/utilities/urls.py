from functools import partial
from urllib.parse import quote

# requests.utils.requote_uri without requests: quote unsafe characters (spaces, unicode),
# keep reserved ones and existing %-escapes as they are
requote_uri = partial(quote, safe="!#$%&'()*+,/:;=?@[]~")
