import { useEffect, useState } from 'react';

type FileEntry = { name: string; path: string; size: number; mtime: string };

type Snapshot = {
  generatedAt: string;
  repoRoot: string;
  framework: string;
  graph: {
    demands?: Array<{ id: string; title: string; status?: string }>;
    requirements?: Array<{ id: string; statement: string }>;
    nodes?: Array<{ id: string; title: string; status: string; track?: string }>;
    gaps?: Array<{ id: string; question: string; severity?: string; status?: string }>;
  };
  intentwise: {
    drafts: FileEntry[];
    ready: FileEntry[];
    active: FileEntry[];
    completed: FileEntry[];
  };
  whyloom: {
    initialized: boolean;
    indexed: boolean;
    decisions: FileEntry[];
    constraints: FileEntry[];
  };
  learnings?: FileEntry[];
  adoSync?: {
    organization?: string;
    project?: string;
    parent_work_item_id?: string;
    nodes?: Record<string, { ado_task_id?: string; action?: string; last_synced_status?: string; parent_work_item_id?: string }>;
  };
  recentCommits?: Array<{ hash: string; date: string; subject: string }>;
  weekly?: {
    hasExecutive: boolean;
    hasTechnical: boolean;
    technicalMarkdown: string;
    weeks: string[];
  };
  archflowGuard?: {
    hasUnarchivedRoot: boolean;
    status: string;
  };
  intakeInventory?: {
    counts: {
      total_present: number;
      new: number;
      modified: number;
      unchanged: number;
      deleted: number;
      delta_to_read: number;
    };
    finops: {
      skipped_bytes: number;
      estimated_tokens_saved: number;
    };
    delta_files: Array<{ repo_path: string; relative_path: string; folder: string; status: string; size_bytes: number; affected_contracts?: string[] }>;
    unchanged_files: Array<{ repo_path: string; relative_path: string; folder: string; status: string; size_bytes: number; contracts?: string[] }>;
    deleted_files: Array<{ repo_path: string; relative_path: string; status: string; affected_contracts?: string[] }>;
    intentwise_prompt: string;
  } | null;
  rawNotes: FileEntry[];
  archSnapshots: string[];
  databricks: {
    hasBundle: boolean;
    hasAzurePipelines?: boolean;
    hasFinOpsBudget?: boolean;
    contracts: FileEntry[];
    resources: FileEntry[];
  };
  embeds: {
    dgeViewer: boolean;
    whyloomMap: boolean;
    archflow: boolean;
    weeklyExec?: boolean;
  };
};

type ActionResult = {
  ok: boolean;
  code: number;
  durationMs: number;
  stdout: string;
  stderr: string;
};

type TabId = 'phase1' | 'phase2' | 'phase3' | 'phase4' | 'history' | 'weekly' | 'visuals';

function PromptRow({ text }: { text: string }) {
  const [copied, setCopied] = useState(false);
  return (
    <div className="prompt-box">
      <span>{text}</span>
      <button
        className="btn"
        onClick={() => {
          navigator.clipboard?.writeText(text);
          setCopied(true);
          setTimeout(() => setCopied(false), 1500);
        }}
      >
        {copied ? 'Copiado!' : 'Copiar'}
      </button>
    </div>
  );
}

export default function App() {
  const [tab, setTab] = useState<TabId>('phase1');
  const [snapshot, setSnapshot] = useState<Snapshot | null>(null);
  const [loading, setLoading] = useState(false);
  const [actionOut, setActionOut] = useState<{ label: string; res: ActionResult } | null>(null);
  const [filePreview, setFilePreview] = useState<{ path: string; content: string } | null>(null);

  // Form states
  const [noteFolder, setNoteFolder] = useState('');
  const [noteTitle, setNoteTitle] = useState('');
  const [noteContent, setNoteContent] = useState('');
  const [intakeContractId, setIntakeContractId] = useState('IW-002');
  const [contextQuery, setContextQuery] = useState('orders medallion revenue pii');
  const [impactTarget, setImpactTarget] = useState('src/databricks_factory/transformations/orders_medallion.py');
  const [embedKind, setEmbedKind] = useState<'dge-viewer' | 'whyloom-map' | 'archflow' | 'pbi-migrated'>('dge-viewer');
  const [weeklyView, setWeeklyView] = useState<'exec' | 'tech'>('exec');
  const [weeklyNonce, setWeeklyNonce] = useState(0);
  const [adoParentId, setAdoParentId] = useState('');
  const [adoNodeId, setAdoNodeId] = useState('NODE-001');
  const [adoTaskId, setAdoTaskId] = useState('');

  async function refresh() {
    const r = await fetch('/api/snapshot');
    const data = await r.json();
    setSnapshot(data);
  }

  useEffect(() => {
    refresh();
  }, []);

  async function runAction(action: string, label: string, param?: string) {
    setLoading(true);
    try {
      const r = await fetch('/api/actions/run', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ action, param }),
      });
      const res: ActionResult = await r.json();
      setActionOut({ label, res });
      await refresh();
    } finally {
      setLoading(false);
    }
  }

  async function createRawNote() {
    if (!noteTitle.trim()) return;
    setLoading(true);
    try {
      await fetch('/api/raw-note', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ folder: noteFolder, title: noteTitle, content: noteContent }),
      });
      setNoteFolder('');
      setNoteTitle('');
      setNoteContent('');
      await refresh();
    } finally {
      setLoading(false);
    }
  }

  async function linkAdoCard() {
    setLoading(true);
    try {
      const r = await fetch('/api/ado-link', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          parentId: adoParentId,
          nodeId: adoNodeId,
          adoTaskId,
        }),
      });
      const res: ActionResult = await r.json();
      setActionOut({ label: 'Vínculo Azure DevOps', res });
      setAdoTaskId('');
      await refresh();
    } finally {
      setLoading(false);
    }
  }

  async function openFile(path: string) {
    const r = await fetch(`/api/file?path=${encodeURIComponent(path)}`);
    if (r.ok) {
      setFilePreview(await r.json());
    }
  }

  const demands = snapshot?.graph?.demands || [];
  const nodes = snapshot?.graph?.nodes || [];
  const doneNodes = nodes.filter((n) => n.status === 'done').length;

  return (
    <div className="layout">
      <aside className="sidebar">
        <div className="brand">
          <h1>COCKPIT DGE-IF</h1>
          <p>Fábrica Agêntica • Databricks</p>
        </div>

        <nav className="nav">
          <button className={tab === 'phase1' ? 'active' : ''} onClick={() => setTab('phase1')}>
            <span>1. Intenção & Impacto</span>
            <span className="pill">{snapshot?.intakeInventory?.counts.delta_to_read ?? snapshot?.rawNotes.length ?? 0} Δ</span>
          </button>
          <button className={tab === 'phase2' ? 'active' : ''} onClick={() => setTab('phase2')}>
            <span>2. Deliberação & Grafo</span>
            <span className="pill">{demands.length} DEM</span>
          </button>
          <button className={tab === 'phase3' ? 'active' : ''} onClick={() => setTab('phase3')}>
            <span>3. Provas L1–L3 & Memória</span>
            <span className="pill">{doneNodes}/{nodes.length}</span>
          </button>
          <button className={tab === 'phase4' ? 'active' : ''} onClick={() => setTab('phase4')}>
            <span>4. Arquitetura & Brief</span>
            <span className="pill">{snapshot?.archSnapshots.length ?? 0}</span>
          </button>
          <button className={tab === 'history' ? 'active' : ''} onClick={() => setTab('history')}>
            <span>Histórico &amp; ADO</span>
            <span className="pill">{snapshot?.recentCommits?.length ?? 0}</span>
          </button>
          <button className={tab === 'weekly' ? 'active' : ''} onClick={() => setTab('weekly')}>
            <span>Status Semanal</span>
            <span className="pill ok">{snapshot?.weekly?.weeks?.[0] || 'Novo'}</span>
          </button>
          <button className={tab === 'visuals' ? 'active' : ''} onClick={() => setTab('visuals')}>
            <span>Visuais Unificados</span>
            <span className="pill ok">HTML</span>
          </button>
        </nav>

        <div className="card">
          <h3>Saúde da Fábrica</h3>
          <div className="muted">DGE Graph: {snapshot ? 'Ativo' : '...'}</div>
          <div className="muted">Whyloom Index: {snapshot?.whyloom.indexed ? 'OK' : 'Pendente'}</div>
          <div className="muted">DABs Bundle: {snapshot?.databricks.hasBundle ? 'databricks.yml' : 'Ausente'}</div>
          <div className="btn-row" style={{ marginTop: 10 }}>
            <button className="btn primary" disabled={loading} onClick={refresh}>Atualizar</button>
            <button className="btn" disabled={loading} onClick={() => runAction('whyloom-doctor', 'Whyloom Doctor')}>Doctor</button>
          </div>
        </div>
      </aside>

      <main className="main">
        <div className="header">
          <div>
            <h2>Esteira Guiada DGE-IF para Projetos de Dados (Databricks)</h2>
            <small>Fonte única da verdade: Git (`graph.json`, `.intentwise/`, `.whyloom/`, `databricks.yml`)</small>
          </div>
          <div className="btn-row">
            <button className="btn" disabled={loading} onClick={() => runAction('dge-validate', 'DGE Validate')}>Validar Grafo</button>
            <button className="btn" disabled={loading} onClick={() => runAction('pytest', 'Pytest L2')}>Rodar Pytest (L2)</button>
            <button className="btn primary" disabled={loading} onClick={() => runAction('dq-gate', 'Data Quality Gate')}>Rodar DQ Gate</button>
            <button className="btn primary" disabled={loading} onClick={() => runAction('finops-gate', 'FinOps Gate')}>Rodar FinOps Gate</button>
          </div>
        </div>

        <div className="grid-4">
          <div className="card">
            <h3>Intentwise</h3>
            <div className="metric">{snapshot?.intentwise.ready.length ?? 0} ready</div>
            <div className="muted">
              {snapshot?.intentwise.drafts.length ?? 0} drafts • {snapshot?.intentwise.active.length ?? 0} active • {snapshot?.intentwise.completed.length ?? 0} done
            </div>
          </div>
          <div className="card">
            <h3>Delivery Graph</h3>
            <div className="metric">{doneNodes}/{nodes.length} nós</div>
            <div className="muted">{demands.length} demandas • {(snapshot?.graph?.gaps || []).length} gaps</div>
          </div>
          <div className="card">
            <h3>Whyloom</h3>
            <div className="metric">{snapshot?.whyloom.decisions.length ?? 0} decisões</div>
            <div className="muted">{snapshot?.whyloom.constraints.length ?? 0} restrições • {snapshot?.whyloom.indexed ? 'Indexado' : 'Sem índice'}</div>
          </div>
          <div className="card">
            <h3>Databricks DABs</h3>
            <div className="metric">{snapshot?.databricks.resources.length ?? 0} recursos</div>
            <div className="muted">{snapshot?.databricks.contracts.length ?? 0} contratos de dados YAML</div>
          </div>
        </div>

        {tab === 'phase1' && (
          <div className="grid-2">
            <div className="card">
              <h3>1A. Nova Nota de Negócio (`docs/raw_notes/**`)</h3>
              <div style={{ display: 'flex', flexDirection: 'column', gap: 10 }}>
                <input
                  placeholder="Subpasta opcional (ex.: comercial, atas/sprint-02, powerbi)"
                  value={noteFolder}
                  onChange={(e) => setNoteFolder(e.target.value)}
                />
                <input
                  placeholder="Ex.: DEM-002-churn-features-gold"
                  value={noteTitle}
                  onChange={(e) => setNoteTitle(e.target.value)}
                />
                <textarea
                  placeholder="Descreva objetivo de negócio, tabelas Bronze/Silver/Gold, regras de qualidade e SLA..."
                  value={noteContent}
                  onChange={(e) => setNoteContent(e.target.value)}
                />
                <button className="btn primary" disabled={loading} onClick={createRawNote}>
                  Salvar Nota Bruta no Git
                </button>
              </div>

              <h3 style={{ marginTop: 18 }}>Inventário Incremental de Arquivos Brutos (Zero-LLM)</h3>
              <div className="muted" style={{ marginBottom: 8 }}>
                <strong>{snapshot?.intakeInventory?.counts.new ?? 0} novos</strong> •{' '}
                <strong>{snapshot?.intakeInventory?.counts.modified ?? 0} alterados</strong> •{' '}
                <span>{snapshot?.intakeInventory?.counts.unchanged ?? 0} já processados</span>{' '}
                (~{snapshot?.intakeInventory?.finops.estimated_tokens_saved ?? 0} tokens economizados)
              </div>
              <div className="btn-row" style={{ marginBottom: 10, alignItems: 'center' }}>
                <button className="btn primary" disabled={loading} onClick={() => runAction('intake-scan', 'Scan Incremental de Arquivos Brutos')}>
                  Escanear Delta (`intake-inventory`)
                </button>
                <input
                  style={{ width: 110 }}
                  placeholder="IW-002"
                  value={intakeContractId}
                  onChange={(e) => setIntakeContractId(e.target.value)}
                />
                <button className="btn" disabled={loading} onClick={() => runAction('intake-mark', `Marcar Processado (${intakeContractId})`, intakeContractId)}>
                  Marcar Processado
                </button>
              </div>
              <ul className="list">
                {(snapshot?.intakeInventory?.delta_files || []).map((f) => (
                  <li key={f.repo_path}>
                    <span>
                      <strong style={{ color: f.status === 'NEW' ? '#3fb950' : '#f5b042' }}>[{f.status}]</strong>{' '}
                      {f.relative_path}
                    </span>
                    <button className="btn" onClick={() => openFile(f.repo_path)}>Inspecionar</button>
                  </li>
                ))}
                {(snapshot?.intakeInventory?.unchanged_files || []).map((f) => (
                  <li key={f.repo_path}>
                    <span className="muted">
                      [OK · {(f.contracts || []).join(',') || 'lido'}] {f.relative_path}
                    </span>
                    <button className="btn" onClick={() => openFile(f.repo_path)}>Ver</button>
                  </li>
                ))}
              </ul>
            </div>

            <div className="card">
              <h3>1B. Consulta de Contexto & Impacto (Whyloom)</h3>
              <div style={{ display: 'flex', flexDirection: 'column', gap: 10 }}>
                <input value={contextQuery} onChange={(e) => setContextQuery(e.target.value)} />
                <button className="btn" disabled={loading} onClick={() => runAction('whyloom-context', 'Whyloom Context', contextQuery)}>
                  Consultar `whyloom context`
                </button>
                <input value={impactTarget} onChange={(e) => setImpactTarget(e.target.value)} />
                <button className="btn" disabled={loading} onClick={() => runAction('whyloom-impact', 'Whyloom Impact', impactTarget)}>
                  Calcular Raio de Impacto (`whyloom impact`)
                </button>
              </div>
              <h3 style={{ marginTop: 18 }}>Onboarding de Projeto Existente (Brownfield)</h3>
              <div className="btn-row" style={{ marginBottom: 10 }}>
                <button className="btn primary" disabled={loading} onClick={() => runAction('onboard-brownfield', 'Onboarding Brownfield (Whyloom)')}>
                  Mapear Legado (`onboard-existing.sh`)
                </button>
              </div>
              <h3>Prompts Oficiais — Fase 1 (Intentwise Incremental / ADO)</h3>
              <PromptRow text={snapshot?.intakeInventory?.intentwise_prompt || 'Use a skill /intentwise para analisar docs/raw_notes/DEM-001-medallion-orders.md e gerar o contrato em .intentwise/drafts/'} />
              <PromptRow text="Use /intentwise para analisar o Work Item ADO #8421 contra este repositório e gerar o contrato em .intentwise/drafts/" />
              <PromptRow text="Approve this contract, but defer implementation." />
            </div>
          </div>
        )}

        {tab === 'phase2' && (
          <div className="grid-2">
            <div className="card">
              <h3>2A. Deliberação & Maestro do Grafo</h3>
              <PromptRow text="/ultrathink Avaliar trade-offs Databricks Serverless SDP vs Jobs para a demanda atual: 3+ opções, matriz e ADR." />
              <PromptRow text="/dge-deliver" />
              <PromptRow text="/dge-execute-graph" />
              <div className="btn-row" style={{ marginTop: 12 }}>
                <button className="btn primary" disabled={loading} onClick={() => runAction('dge-status', 'DGE Status')}>Atualizar Status & Viewer</button>
                <button className="btn" disabled={loading} onClick={() => runAction('dge-validate', 'DGE Validate')}>Validar Schema & Ciclos</button>
              </div>
            </div>
            <div className="card">
              <h3>2B. Contratos de Dados & Recursos Databricks</h3>
              <ul className="list">
                {(snapshot?.databricks.contracts || []).map((f) => (
                  <li key={f.path}>
                    <span>Contrato: {f.name}</span>
                    <button className="btn" onClick={() => openFile(f.path)}>Ver YAML</button>
                  </li>
                ))}
                {(snapshot?.databricks.resources || []).map((f) => (
                  <li key={f.path}>
                    <span>DABs: {f.name}</span>
                    <button className="btn" onClick={() => openFile(f.path)}>Ver YAML</button>
                  </li>
                ))}
              </ul>
            </div>
          </div>
        )}

        {tab === 'phase3' && (
          <div className="grid-2">
            <div className="card">
              <h3>3A. Provas Físicas L1–L3 (Databricks & Qualidade)</h3>
              <div className="btn-row">
                <button className="btn primary" disabled={loading} onClick={() => runAction('pytest', 'L2 Pytest')}>L2: Pytest Medallion</button>
                <button className="btn primary" disabled={loading} onClick={() => runAction('dq-gate', 'L2/L3 DQ Gate')}>L2/L3: DQ Contract Gate</button>
                <button className="btn primary" disabled={loading} onClick={() => runAction('finops-gate', 'FinOps Gate')}>FinOps: Serverless & Budget</button>
                <button className="btn" disabled={loading} onClick={() => runAction('ado-sync', 'Azure DevOps Sync (Dry-Run)')}>Azure DevOps: Sync Dry-Run</button>
                <button className="btn" disabled={loading} onClick={() => runAction('secrets-scan', 'Secrets Scanner')}>Segurança: Scan Segredos</button>
                <button className="btn" disabled={loading} onClick={() => runAction('dabs-validate', 'L1 DABs Validate')}>L1: DABs Validate</button>
                <button className="btn primary" disabled={loading} onClick={() => runAction('pbi-gate', 'Power BI-as-Code Gate (TMDL/PBIR)')}>Power BI: Gate TMDL/PBIR</button>
                <button className="btn primary" disabled={loading} onClick={() => runAction('pbi-regression', 'Power BI Regressão R1–R6 + Rebuild')}>Power BI: Regressão R1–R6</button>
                <button className="btn" disabled={loading} onClick={() => runAction('pbi-parity', 'Paridade DAX ↔ UC Metric View (30/30)')}>Power BI ↔ Metric View</button>
                <button className="btn" disabled={loading} onClick={() => runAction('pbi-migrate', 'Migrar PBIP → HTML + Metric View')}>Power BI → HTML/SQL</button>
                <button className="btn primary" disabled={loading} onClick={() => runAction('compound-refresh', 'Consolidar Aprendizados & Grafos')}>Aprendizados → Atualizar Grafos</button>
                <button className="btn" disabled={loading} onClick={() => runAction('whyloom-index', 'Whyloom Re-index')}>Reindexar Whyloom</button>
              </div>
              <div style={{ marginTop: 12 }} className="muted">
                DevOps CI/CD: {snapshot?.databricks.hasAzurePipelines ? 'azure-pipelines.yml + GitHub Actions' : 'Não configurado'} • FinOps Policy: {snapshot?.databricks.hasFinOpsBudget ? 'finops_budget.yaml' : 'Ausente'}
              </div>
            </div>
            <div className="card">
              <h3>3B. Auditoria, Rationale & Outcome Brief</h3>
              <PromptRow text="/dge-review" />
              <PromptRow text="/dge-compound" />
              <PromptRow text="Feche esta entrega com um Outcome Brief (/outcome-brief) citando provas [direct/pass]." />
            </div>
          </div>
        )}

        {tab === 'phase4' && (
          <div className="grid-2">
            <div className="card">
              <h3>4A. Visualização Medallion &amp; Guard de Versionamento Archflow</h3>
              {snapshot?.archflowGuard?.hasUnarchivedRoot && (
                <div style={{ background: 'rgba(251,191,36,0.14)', border: '1px solid var(--amber)', borderRadius: 8, padding: 10, marginBottom: 10, fontSize: 12 }}>
                  <strong>⚠️ Atenção (Sobrescrita Archflow):</strong> existe um <code>architecture-diagram.html</code> na raiz ainda não versionado! Arquive antes de rodar outro comando <code>/archflow*</code>.
                </div>
              )}
              <PromptRow text="/archflow-walkthrough" />
              <PromptRow text="/archflow-slides" />
              <PromptRow text="./scripts/archive-delivery.sh DEM-001 walkthrough" />
              <div className="btn-row" style={{ marginTop: 10 }}>
                <button className="btn primary" disabled={loading} onClick={() => runAction('archflow-guard', 'Validar Versionamento Archflow')}>
                  Validar Guard Archflow
                </button>
                <button className="btn primary" disabled={loading} onClick={() => runAction('archflow-archive', 'Arquivar Archflow (DEM-001)', 'DEM-001')}>
                  Versionar &amp; Arquivar Agora
                </button>
                <button className="btn" disabled={loading} onClick={() => runAction('whyloom-map', 'Gerar Mapa Whyloom')}>
                  Atualizar Mapa Whyloom HTML
                </button>
              </div>
            </div>
            <div className="card">
              <h3>4B. Snapshots Versionados (`docs/architecture/`)</h3>
              <ul className="list">
                {(snapshot?.archSnapshots || []).map((s) => (
                  <li key={s}><span>{s}</span><span className="pill ok">arquivado</span></li>
                ))}
              </ul>
            </div>
          </div>
        )}

        {tab === 'history' && (
          <div className="grid-2">
            <div className="card">
              <h3>Atividades do Grafo &amp; Vínculo Azure DevOps</h3>
              <div className="muted" style={{ marginBottom: 10 }}>
                Parent PBI/Feature atual: <strong>{snapshot?.adoSync?.parent_work_item_id || 'não vinculado'}</strong>
              </div>
              <ul className="list">
                {nodes.map((n) => {
                  const adoId = snapshot?.adoSync?.nodes?.[n.id]?.ado_task_id || '—';
                  return (
                    <li key={n.id}>
                      <span><strong>{n.id}</strong> — {n.title}</span>
                      <span>
                        <span className={`pill ${n.status === 'done' ? 'ok' : 'warn'}`}>{n.status}</span>{' '}
                        <span className="pill">ADO: {adoId}</span>
                      </span>
                    </li>
                  );
                })}
              </ul>
              <h3 style={{ marginTop: 16 }}>Vincular Card do Azure DevOps</h3>
              <div style={{ display: 'flex', flexDirection: 'column', gap: 8 }}>
                <input
                  placeholder="Parent PBI / Story ID no Azure Boards (ex.: 8421)"
                  value={adoParentId}
                  onChange={(e) => setAdoParentId(e.target.value)}
                />
                <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr', gap: 8 }}>
                  <input placeholder="Nó DGE (ex.: NODE-001)" value={adoNodeId} onChange={(e) => setAdoNodeId(e.target.value)} />
                  <input placeholder="ID da Task ADO (ex.: 9001)" value={adoTaskId} onChange={(e) => setAdoTaskId(e.target.value)} />
                </div>
                <button className="btn primary" disabled={loading} onClick={linkAdoCard}>
                  Salvar Vínculo no Grafo &amp; sync/ado.json
                </button>
              </div>
            </div>

            <div className="card">
              <h3>Linha do Tempo Unificada (Contratos, Decisões, Lições &amp; Git)</h3>
              <div className="muted" style={{ marginBottom: 6 }}>Contratos Concluídos (.intentwise/completed/)</div>
              <ul className="list" style={{ marginBottom: 12 }}>
                {(snapshot?.intentwise.completed || []).map((f) => (
                  <li key={f.path}><span>{f.name}</span><button className="btn" onClick={() => openFile(f.path)}>Abrir</button></li>
                ))}
              </ul>
              <div className="muted" style={{ marginBottom: 6 }}>Decisões Whyloom &amp; Aprendizados DGE</div>
              <ul className="list" style={{ marginBottom: 12 }}>
                {(snapshot?.whyloom.decisions || []).map((f) => (
                  <li key={f.path}><span>DEC: {f.name}</span><button className="btn" onClick={() => openFile(f.path)}>Abrir</button></li>
                ))}
                {(snapshot?.learnings || []).map((f) => (
                  <li key={f.path}><span>LRN: {f.name}</span><button className="btn" onClick={() => openFile(f.path)}>Abrir</button></li>
                ))}
              </ul>
              <div className="muted" style={{ marginBottom: 6 }}>Commits Recentes no Git</div>
              <ul className="list">
                {(snapshot?.recentCommits || []).slice(0, 8).map((c) => (
                  <li key={c.hash}><span><code>{c.hash}</code> {c.subject}</span><span className="pill">{c.date}</span></li>
                ))}
              </ul>
            </div>
          </div>
        )}

        {tab === 'weekly' && (
          <div className="card">
            <div className="header" style={{ marginBottom: 12 }}>
              <div>
                <h3>Status Semanal Automático — Gestão (Slides) &amp; Técnico (Brief-Spec)</h3>
                <div className="muted">Semanas arquivadas: {(snapshot?.weekly?.weeks || []).join(', ') || 'nenhuma ainda'}</div>
              </div>
              <div className="btn-row">
                <button
                  className="btn primary"
                  disabled={loading}
                  onClick={async () => {
                    await runAction('weekly-generate', 'Gerar Status Semanal (Gestão + Técnico)');
                    setWeeklyNonce((n) => n + 1);
                  }}
                >
                  Gerar Status Semanal Agora
                </button>
                <button className={weeklyView === 'exec' ? 'btn primary' : 'btn'} onClick={() => setWeeklyView('exec')}>
                  Visão Gestão (Slides HTML)
                </button>
                <button className={weeklyView === 'tech' ? 'btn primary' : 'btn'} onClick={() => setWeeklyView('tech')}>
                  Visão Técnica (Markdown / Brief-Spec)
                </button>
              </div>
            </div>
            {weeklyView === 'exec' ? (
              <iframe className="embed-frame" src={`/api/embed/weekly-exec?v=${weeklyNonce}`} title="Status Semanal Executivo" />
            ) : (
              <pre className="terminal" style={{ maxHeight: '70vh' }}>
                {snapshot?.weekly?.technicalMarkdown || 'Clique em "Gerar Status Semanal Agora" para criar o relatório técnico.'}
              </pre>
            )}
          </div>
        )}

        {tab === 'visuals' && (
          <div className="card">
            <div className="header" style={{ marginBottom: 12 }}>
              <h3>Visuais Unificados do Repositório</h3>
              <div className="btn-row">
                <button className={embedKind === 'dge-viewer' ? 'btn primary' : 'btn'} onClick={() => setEmbedKind('dge-viewer')}>
                  Delivery Graph Viewer
                </button>
                <button className={embedKind === 'whyloom-map' ? 'btn primary' : 'btn'} onClick={() => setEmbedKind('whyloom-map')}>
                  Whyloom Map
                </button>
                <button className={embedKind === 'archflow' ? 'btn primary' : 'btn'} onClick={() => setEmbedKind('archflow')}>
                  Archflow Medallion
                </button>
                <button className={embedKind === 'pbi-migrated' ? 'btn primary' : 'btn'} onClick={() => setEmbedKind('pbi-migrated')}>
                  Power BI → Web HTML
                </button>
              </div>
            </div>
            <iframe className="embed-frame" src={`/api/embed/${embedKind}`} title={embedKind} />
          </div>
        )}

        {filePreview && (
          <div className="card">
            <div className="header" style={{ marginBottom: 8 }}>
              <h3>Visualizador: {filePreview.path}</h3>
              <button className="btn" onClick={() => setFilePreview(null)}>Fechar</button>
            </div>
            <pre className="terminal">{filePreview.content}</pre>
          </div>
        )}

        {actionOut && (
          <div className="card">
            <div className="header" style={{ marginBottom: 8 }}>
              <h3>
                Saída: {actionOut.label}{' '}
                <span className={`pill ${actionOut.res.ok ? 'ok' : 'warn'}`}>
                  {actionOut.res.ok ? 'PASS' : `EXIT ${actionOut.res.code}`} • {actionOut.res.durationMs}ms
                </span>
              </h3>
              <button className="btn" onClick={() => setActionOut(null)}>Limpar</button>
            </div>
            <pre className="terminal">{actionOut.res.stdout || actionOut.res.stderr || '(sem saída)'}</pre>
          </div>
        )}
      </main>
    </div>
  );
}
