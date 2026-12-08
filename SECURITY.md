# Security and privacy

pbi-retrofit has no network code and never reads report data, but it reads report metadata, which
can be sensitive. If you find a way the tool could leak something (a file copied where it should not
be, data from the cache read or written, a name left in an anonymized inventory), please report it
privately through [GitHub security advisories](https://github.com/edneyroberto/pbi-retrofit/security/advisories/new),
not in a public issue.

*Em português:* se encontrar um jeito de a ferramenta vazar algo (um arquivo copiado onde não
devia, dados do cache lidos ou gravados, um nome que sobrou num inventário anonimizado), relate de
forma privada pelo link acima, e não numa issue pública.
