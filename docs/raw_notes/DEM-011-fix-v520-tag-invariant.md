# DEM-011 — Invariante Comportamental da Tag `v5.2.0` em `test_r4_b6_presentations_and_versioning.py` pós-`git filter-repo`

Após a higienização do histórico Git com `git filter-repo` (autorizada pelo proprietário), todos os SHAs históricos mudaram mantendo intacto o conteúdo das tags. O teste `tests/test_r4_b6_presentations_and_versioning.py` ainda comparava `v5.2.0` contra prefixos de SHA pré-rewrite (`3583863`/`a594034`). Substituir por verificação comportamental real (`v5.2.0` preserva `spec_version: "5.2.0"`, é ancestral estrito de `HEAD` e difere de `HEAD`).
