// Pantalla Drawer: plantilla table-filter de Astryx (colección plana con filtro, Table y panel de detalle redimensionable)
// sobre GET /api/view?vista=drawer. Solo lectura: la promoción a tarea es `deskops add task --from-drawer`, se muestra su comando.
import {useState} from 'react';
import {HStack, VStack} from '@astryxdesign/core/Layout';
import {Heading, Text} from '@astryxdesign/core/Text';
import {Badge} from '@astryxdesign/core/Badge';
import {Button} from '@astryxdesign/core/Button';
import {Divider} from '@astryxdesign/core/Divider';
import {Link} from '@astryxdesign/core/Link';
import {MetadataList, MetadataListItem} from '@astryxdesign/core/MetadataList';
import {Table, type TableColumn} from '@astryxdesign/core/Table';
import {TextInput} from '@astryxdesign/core/TextInput';
import {Token} from '@astryxdesign/core/Token';
import {Toolbar} from '@astryxdesign/core/Toolbar';
import {useView, type DrawerItem} from '../api';
import {drawerTitle, viewSuffix} from '../actions';
import type {ScreenProps} from './Board';
import {Loading, Prose, SplitPage} from './shared';

export function DrawerView({desk, refreshKey}: ScreenProps) {
  const state = useView<{tasks: DrawerItem[]; count: number}>(viewSuffix('drawer', {desk, refresh: refreshKey}));
  const [selected, setSelected] = useState<string | null>(null);
  const [query, setQuery] = useState('');
  const [copyStatus, setCopyStatus] = useState<string | null>(null);

  const copyCommand = async (command: string) => {
    try {
      await navigator.clipboard.writeText(command);
      setCopyStatus('Copiado.');
    } catch (e) {
      setCopyStatus(`No se pudo copiar (${String(e)}); selecciona el texto y cópialo a mano.`);
    }
  };
  return (
    <Loading state={state}>
      {drawer => {
        const item = drawer.tasks.find(t => t.id === selected);
        const q = query.trim().toLowerCase();
        const rows = drawer.tasks.filter(t => !q || `${drawerTitle(t)} ${t.path ?? ''}`.toLowerCase().includes(q));
        const columns: TableColumn<DrawerItem>[] = [
          {
            key: 'title',
            header: 'Elemento',
            renderCell: (t: DrawerItem) => (
              <VStack gap={0.5}>
                <Link href="#" onClick={(e: {preventDefault?: () => void}) => { e?.preventDefault?.(); setSelected(t.id); setCopyStatus(null); }}>
                  <Text type="body" weight={t.id === selected ? 'bold' : 'semibold'}>{drawerTitle(t)}</Text>
                </Link>
                {t.path && <Text type="supporting" color="secondary">{t.path}</Text>}
              </VStack>
            ),
          },
          {key: 'status', header: 'Estado', renderCell: (t: DrawerItem) => (t.status ? <Token size="sm" label={t.status} /> : <Text color="secondary">—</Text>)},
        ];
        return (
          <SplitPage
            title="Drawer"
            hint="Trabajo diferido · una tarea se escribe con deskops add task --from-drawer"
            actions={<Badge label={`${drawer.count} elementos`} variant="neutral" />}
            selectedId={item?.id ?? null}
            onClose={() => setSelected(null)}
            inspectorLabel="Elemento del drawer"
            emptyTitle="Ningún elemento elegido"
            emptyDescription="Elige un elemento de la tabla para ver su detalle."
            inspector={
              item ? (
                <>
                  <VStack gap={2}>
                    {item.status && <Token size="sm" label={item.status} />}
                    <Heading level={2}>{drawerTitle(item)}</Heading>
                  </VStack>
                  {item.command && (
                    <VStack gap={2}>
                      <Text type="supporting" color="secondary">Pasar al desk: autorar la tarea con este comando (no hay botón que escriba).</Text>
                      <Text type="supporting" style={{fontFamily: 'monospace', whiteSpace: 'pre-wrap', wordBreak: 'break-all'}}>{item.command}</Text>
                      <HStack gap={2} vAlign="center">
                        <Button size="sm" label="Copiar comando" variant="secondary" onClick={() => void copyCommand(item.command ?? '')} />
                        {copyStatus && <Text type="supporting" color="secondary">{copyStatus}</Text>}
                      </HStack>
                    </VStack>
                  )}
                  <Divider />
                  <MetadataList columns="single">
                    <MetadataListItem label="Ruta"><Text type="supporting" style={{wordBreak: 'break-all'}}>{item.path ?? '—'}</Text></MetadataListItem>
                  </MetadataList>
                  <Prose text={item.markdown.replace(/^---[\s\S]*?---\n/, '')} />
                </>
              ) : null
            }>
            <VStack gap={0}>
              <Toolbar
                label="Filtrar el drawer"
                gap={2}
                startContent={<TextInput label="Buscar en el drawer" isLabelHidden size="sm" placeholder="Buscar en el drawer…" value={query} onChange={setQuery} hasClear width={280} />}
                endContent={<Text type="supporting" color="secondary">{rows.length} de {drawer.count}</Text>}
              />
              <Table data={rows} columns={columns} idKey="id" density="balanced" dividers="rows" hasHover textOverflow="wrap" />
            </VStack>
          </SplitPage>
        );
      }}
    </Loading>
  );
}
