// Pantalla Flujo: el ciclo de vida del desk como BPMN 2.0 (GET /api/flow). El XML lo genera specIR
// desde los documentos de desk/lifecycle; aquí solo se visualiza (bpmn-js en modo visor) y se
// marcan los rituales donde hay tareas abiertas con una insignia (overlay), sin tocar el layout.
import {useEffect, useRef, useState} from 'react';
import NavigatedViewer from 'bpmn-js/lib/NavigatedViewer';
import 'bpmn-js/dist/assets/diagram-js.css';
import {Layout, LayoutContent, VStack} from '@astryxdesign/core/Layout';
import {Heading, Text} from '@astryxdesign/core/Text';
import {List, ListItem} from '@astryxdesign/core/List';
import {Token} from '@astryxdesign/core/Token';
import {useApi} from '../api';
import type {ScreenProps} from './Board';
import {Loading, ScreenHeader} from './shared';

type OpenTask = {id: string; title: string; status: string};
export type Flow = {
  title: string; format: 'bpmn'; bpmn: string; renderer: string;
  elements: Record<string, string>; tasks: Record<string, OpenTask[]>;
};

const MARKER = 'ritual-con-tareas';

function Diagram({flow, onPick}: {flow: Flow; onPick: (ritual: string | null) => void}) {
  const host = useRef<HTMLDivElement>(null);
  const [error, setError] = useState<string | null>(null);
  useEffect(() => {
    if (!host.current) return;
    const viewer = new NavigatedViewer({container: host.current});
    let alive = true;
    viewer.importXML(flow.bpmn).then(() => {
      if (!alive) return;
      const canvas = viewer.get('canvas') as {zoom: (v: string) => void; addMarker: (id: string, m: string) => void};
      const overlays = viewer.get('overlays') as {add: (id: string, o: unknown) => void};
      requestAnimationFrame(() => { (canvas as unknown as {resized: () => void}).resized(); canvas.zoom('fit-viewport'); });
      const byElement = new Map(Object.entries(flow.elements).map(([ritual, id]) => [id, ritual]));
      for (const [ritual, tasks] of Object.entries(flow.tasks)) {
        const id = flow.elements[ritual];
        if (!id || tasks.length === 0) continue;
        canvas.addMarker(id, MARKER);
        const badge = document.createElement('div');
        badge.className = 'flujo-badge';
        badge.textContent = String(tasks.length);
        badge.title = tasks.map(t => t.title).join('\n');
        overlays.add(id, {position: {top: -10, right: 10}, html: badge});
      }
      (viewer.get('eventBus') as {on: (e: string, f: (ev: {element: {id: string}}) => void) => void}).on('element.click', ev => {
        onPick(byElement.get(ev.element.id) ?? null);
      });
    }).catch((e: unknown) => alive && setError(String(e)));
    return () => { alive = false; viewer.destroy(); };
  }, [flow]);
  return (
    <>
      <style>{`
        .flujo-badge { background: #b3261e; color: #fff; border-radius: 10px; min-width: 20px; height: 20px; padding: 0 6px;
          font: 600 12px/20px system-ui, sans-serif; text-align: center; }
        .${MARKER} .djs-visual > rect { stroke: #b3261e !important; stroke-width: 3px !important; fill: #fdecea !important; }
        .bjs-powered-by { display: none; }
      `}</style>
      {error && <Text color="secondary">No se pudo dibujar el BPMN: {error}</Text>}
      <div ref={host} data-testid="flujo-bpmn" style={{width: '100%', height: 420, borderBottom: '1px solid var(--color-border-default, #d0d0d0)', background: '#fff'}} />
    </>
  );
}

export function FlujoView({desk, refreshKey}: ScreenProps) {
  const query = new URLSearchParams();
  if (desk) query.set('desk', desk);
  if (refreshKey) query.set('_r', String(refreshKey));
  const state = useApi<Flow>(`/api/flow${query.size ? `?${query}` : ''}`);
  const [picked, setPicked] = useState<string | null>(null);
  return (
    <Layout
      height="fill"
      header={<ScreenHeader title="Flujo" hint="Ciclo de vida de una tarea · BPMN generado por specIR desde desk/lifecycle" />}
      content={
        <LayoutContent role="main" padding={0}>
          <Loading state={state}>
            {flow => {
              const total = Object.values(flow.tasks).reduce((n, list) => n + list.length, 0);
              const shown = picked ? {[picked]: flow.tasks[picked] ?? []} : flow.tasks;
              return (
                <VStack gap={0}>
                  <Diagram flow={flow} onPick={setPicked} />
                  <VStack gap={3} padding={6}>
                    <Heading level={3}>{total} tarea(s) abierta(s) en el ciclo{picked ? ` · ${picked}` : ''}</Heading>
                    <Text type="supporting" color="secondary">Clic en un ritual filtra; clic fuera quita el filtro.</Text>
                    <List density="compact" hasDividers>
                      {Object.entries(shown).map(([ritual, tasks]) => (
                        <ListItem key={ritual} label={ritual} description={tasks.map(t => t.id).join(', ') || '—'} endContent={<Token size="sm" label={String(tasks.length)} />} />
                      ))}
                    </List>
                  </VStack>
                </VStack>
              );
            }}
          </Loading>
        </LayoutContent>
      }
    />
  );
}
