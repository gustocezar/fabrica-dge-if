# Integração Opcional: Understand-Anything (Onboarding & Visão de Domínio)

O [KnowifyLab/Understand-Anything](https://github.com/KnowifyLab/Understand-Anything) complementa o **Whyloom** e o **Archflow** nesta fábrica:

| Ferramenta | Quando usar | Custo de Tokens |
| :--- | :--- | :--- |
| **Whyloom** | Dia a dia e em todo commit (`context`, `impact`, rationale governado, CI) | **Zero** (100% determinístico) |
| **Archflow** | Apresentações executivas (`/archflow-slides`) e walkthrough Medallion (`/archflow-walkthrough`) | Baixo |
| **Understand-Anything** | **Onboarding Brownfield** de grandes repos Databricks, **Tours Guiados** e **Visão de Domínio de Negócio (`/understand-domain`)** para PMs/analistas | Alto na 1ª varredura (depois incremental) |

## Como ativar quando quiser
- **Antigravity:** `agy plugin install https://github.com/KnowifyLab/Understand-Anything/tree/main/understand-anything-plugin`
- **Copilot CLI:** `copilot plugin install KnowifyLab/Understand-Anything:understand-anything-plugin`
- **Codex:** `curl -fsSL https://raw.githubusercontent.com/KnowifyLab/Understand-Anything/main/install.sh | bash -s codex`

## O que commitar
O `.gitignore` deste repositório já ignora `.ua/intermediate/` e `.ua/diff-overlay.json`. O grafo final `.ua/knowledge-graph.json` pode ser versionado para qualquer pessoa do time abrir offline com:
```bash
npx https://github.com/KnowifyLab/Understand-Anything/releases/latest/download/understand-anything-viewer.tgz .
```
