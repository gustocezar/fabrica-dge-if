import { useMemo, useState } from 'react';
import {
  flexRender,
  getCoreRowModel,
  getFilteredRowModel,
  getSortedRowModel,
  useReactTable,
  type ColumnDef,
  type SortingState,
} from '@tanstack/react-table';
import { ArrowUpDown, Download, Search } from 'lucide-react';
import type { CountryMetricRow } from './ExecutiveCharts';

export type LineageItem = {
  measure: string;
  pbi_dax: string;
  uc_sql: string;
};

type CountryMatrixTableProps = {
  rows: CountryMetricRow[];
  activeCountry: string;
  onSelectCountry: (country: string) => void;
};

const CURRENCY_PREFIX: Record<string, string> = { BRL: 'R$', USD: 'US$', MXN: 'MX$' };
const fmtNative = (v: number, ccy?: string) => {
  const sym = (ccy && CURRENCY_PREFIX[ccy]) || (ccy || '');
  return `${sym ? sym + ' ' : ''}${v.toLocaleString('pt-BR', { minimumFractionDigits: 2, maximumFractionDigits: 2 })}`;
};

function exportCsv(filename: string, headers: string[], bodyRows: string[][]) {
  const esc = (cell: string) => `"${cell.replaceAll('"', '""')}"`;
  const csv = [headers.map(esc).join(','), ...bodyRows.map((r) => r.map(esc).join(','))].join('\n');
  const blob = new Blob([`\uFEFF${csv}`], { type: 'text/csv;charset=utf-8;' });
  const url = URL.createObjectURL(blob);
  const a = document.createElement('a');
  a.href = url;
  a.download = filename;
  a.click();
  URL.revokeObjectURL(url);
}

export function CountryMatrixTable({ rows, activeCountry, onSelectCountry }: CountryMatrixTableProps) {
  const [sorting, setSorting] = useState<SortingState>([{ id: 'net', desc: true }]);
  const [globalFilter, setGlobalFilter] = useState('');

  const columns = useMemo<ColumnDef<CountryMetricRow>[]>(
    () => [
      {
        accessorKey: 'country',
        header: 'País',
        cell: (info) => (
          <strong className="country-pill">{String(info.getValue())}</strong>
        ),
      },
      {
        accessorKey: 'currency',
        header: 'Moeda',
        cell: (info) => <span className="tag">{String(info.getValue() || 'Nativa')}</span>,
      },
      {
        accessorKey: 'gross',
        header: 'Receita Bruta',
        cell: (info) => fmtNative(Number(info.getValue()), info.row.original.currency),
      },
      {
        accessorKey: 'net',
        header: 'Receita Líquida',
        cell: (info) => (
          <strong className="num-highlight">
            {fmtNative(Number(info.getValue()), info.row.original.currency)}
          </strong>
        ),
      },
      {
        accessorKey: 'orders',
        header: 'Pedidos',
        cell: (info) => Math.round(Number(info.getValue())).toLocaleString('pt-BR'),
      },
      {
        accessorKey: 'avgTicket',
        header: 'Ticket Médio',
        cell: (info) => fmtNative(Number(info.getValue()), info.row.original.currency),
      },
      {
        accessorKey: 'marginPct',
        header: 'Margem %',
        cell: (info) => (
          <span className="margin-chip">{(Number(info.getValue()) * 100).toFixed(1)}%</span>
        ),
      },
    ],
    []
  );

  const table = useReactTable({
    data: rows,
    columns,
    state: { sorting, globalFilter },
    onSortingChange: setSorting,
    onGlobalFilterChange: setGlobalFilter,
    getCoreRowModel: getCoreRowModel(),
    getSortedRowModel: getSortedRowModel(),
    getFilteredRowModel: getFilteredRowModel(),
  });

  const filteredRows = table.getFilteredRowModel().rows;
  const totalOrders = filteredRows.reduce((acc, r) => acc + r.original.orders, 0);
  const isFiltered = globalFilter.trim().length > 0;

  return (
    <section className="panel">
      <div className="panel-head">
        <div>
          <h2>Matriz Analítica por País &amp; Moeda Nativa</h2>
          <p className="panel-sub">Ordenável e filtrável com TanStack Table • Clique na linha para cross-filter</p>
        </div>
        <div className="panel-actions">
          <div className="search-box">
            <Search size={14} />
            <input
              type="search"
              value={globalFilter}
              onChange={(e) => setGlobalFilter(e.target.value)}
              placeholder="Filtrar país/moeda..."
              aria-label="Filtrar matriz por país ou moeda"
            />
          </div>
          <button
            type="button"
            className="btn icon-btn"
            onClick={() =>
              exportCsv(
                'matriz-executiva-pedidos.csv',
                ['Pais', 'Moeda', 'Receita_Bruta', 'Receita_Liquida', 'Pedidos', 'Ticket_Medio', 'Margem_Pct'],
                filteredRows.map((r) => [
                  r.original.country,
                  r.original.currency || 'Nativa',
                  r.original.gross.toFixed(2),
                  r.original.net.toFixed(2),
                  String(Math.round(r.original.orders)),
                  r.original.avgTicket.toFixed(2),
                  (r.original.marginPct * 100).toFixed(2),
                ])
              )
            }
          >
            <Download size={14} />
            <span>Exportar CSV</span>
          </button>
        </div>
      </div>

      <div className="table-wrap">
        <table className="tanstack-table">
          <thead>
            {table.getHeaderGroups().map((hg) => (
              <tr key={hg.id}>
                {hg.headers.map((header) => (
                  <th
                    key={header.id}
                    onClick={header.column.getToggleSortingHandler()}
                    className="sortable-th"
                  >
                    <span className="th-inner">
                      {flexRender(header.column.columnDef.header, header.getContext())}
                      <ArrowUpDown size={12} />
                    </span>
                  </th>
                ))}
              </tr>
            ))}
          </thead>
          <tbody>
            {table.getRowModel().rows.length === 0 ? (
              <tr>
                <td colSpan={7} className="empty-table-cell">
                  Nenhum país ou moeda corresponde a &ldquo;{globalFilter}&rdquo;.
                </td>
              </tr>
            ) : (
              table.getRowModel().rows.map((row) => {
                const isSelected = activeCountry === row.original.country;
                return (
                  <tr
                    key={row.id}
                    className={isSelected ? 'row-selected' : 'row-clickable'}
                    onClick={() => onSelectCountry(isSelected ? 'ALL' : row.original.country)}
                  >
                    {row.getVisibleCells().map((cell) => (
                      <td key={cell.id}>{flexRender(cell.column.columnDef.cell, cell.getContext())}</td>
                    ))}
                  </tr>
                );
              })
            )}
          </tbody>
          <tfoot>
            <tr className="total-row">
              <td><strong>{isFiltered ? 'Total filtrado (Adimensional)' : 'Total (Adimensional)'}</strong></td>
              <td><span className="tag">Sem soma mista</span></td>
              <td>—</td>
              <td>—</td>
              <td><strong>{Math.round(totalOrders).toLocaleString('pt-BR')}</strong></td>
              <td>—</td>
              <td>—</td>
            </tr>
          </tfoot>
        </table>
      </div>
    </section>
  );
}

type LineageDataTableProps = {
  lineage: LineageItem[];
  parityBadgeText: string;
  parityPassed: boolean;
};

export function LineageDataTable({ lineage, parityBadgeText, parityPassed }: LineageDataTableProps) {
  const [sorting, setSorting] = useState<SortingState>([]);
  const [globalFilter, setGlobalFilter] = useState('');

  const columns = useMemo<ColumnDef<LineageItem>[]>(
    () => [
      {
        accessorKey: 'measure',
        header: 'Medida',
        cell: (info) => <strong>{String(info.getValue())}</strong>,
      },
      {
        accessorKey: 'pbi_dax',
        header: 'Expressão DAX Original (Power BI TMDL)',
        cell: (info) => <code>{String(info.getValue())}</code>,
      },
      {
        accessorKey: 'uc_sql',
        header: 'Expressão Unity Catalog Metric View (YAML 1.1)',
        cell: (info) => <code className="sql-inline">{String(info.getValue())}</code>,
      },
    ],
    []
  );

  const table = useReactTable({
    data: lineage,
    columns,
    state: { sorting, globalFilter },
    onSortingChange: setSorting,
    onGlobalFilterChange: setGlobalFilter,
    getCoreRowModel: getCoreRowModel(),
    getSortedRowModel: getSortedRowModel(),
    getFilteredRowModel: getFilteredRowModel(),
  });

  return (
    <section className="panel">
      <div className="panel-head">
        <div>
          <h2>Linhagem Auditável: Power BI DAX → Unity Catalog Metric View (YAML 1.1)</h2>
          <p className="panel-sub">Tabela interativa TanStack Table com busca e ordenação por medida</p>
        </div>
        <div className="panel-actions">
          <div className="search-box">
            <Search size={14} />
            <input
              type="search"
              value={globalFilter}
              onChange={(e) => setGlobalFilter(e.target.value)}
              placeholder="Buscar medida ou DAX..."
              aria-label="Buscar na linhagem DAX para SQL"
            />
          </div>
          <span className={`badge ${parityPassed ? 'ok' : 'info'}`}>{parityBadgeText}</span>
        </div>
      </div>
      <div className="table-wrap">
        <table className="tanstack-table">
          <thead>
            {table.getHeaderGroups().map((hg) => (
              <tr key={hg.id}>
                {hg.headers.map((header) => (
                  <th
                    key={header.id}
                    onClick={header.column.getToggleSortingHandler()}
                    className="sortable-th"
                  >
                    <span className="th-inner">
                      {flexRender(header.column.columnDef.header, header.getContext())}
                      <ArrowUpDown size={12} />
                    </span>
                  </th>
                ))}
              </tr>
            ))}
          </thead>
          <tbody>
            {table.getRowModel().rows.map((row) => (
              <tr key={row.id}>
                {row.getVisibleCells().map((cell) => (
                  <td key={cell.id}>{flexRender(cell.column.columnDef.cell, cell.getContext())}</td>
                ))}
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </section>
  );
}
