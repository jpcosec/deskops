// Piezas compartidas de las pantallas: Page, estados de carga y prosa/listados.
import {createContext, useContext, type ReactNode} from 'react';
import {Card} from '@astryxdesign/core/Card';
import {HStack, VStack} from '@astryxdesign/core/Stack';
import {Heading, Text} from '@astryxdesign/core/Text';
import {Layout, LayoutContent, LayoutHeader, LayoutPanel, StackItem} from '@astryxdesign/core/Layout';
import {ResizeHandle, useResizable} from '@astryxdesign/core/Resizable';
import {BottomSheet} from '@astryxdesign/core/BottomSheet';
import {EmptyState} from '@astryxdesign/core/EmptyState';
import {Skeleton} from '@astryxdesign/core/Skeleton';
import {Icon} from '@astryxdesign/core/Icon';
import {useMediaQuery} from '@astryxdesign/core/hooks';
import {InboxIcon} from '@heroicons/react/24/outline';
import {Dialog} from '@astryxdesign/core/Dialog';
import {Button} from '@astryxdesign/core/Button';
import {Badge} from '@astryxdesign/core/Badge';
import {Link} from '@astryxdesign/core/Link';
import type {Card as TaskCard, Loaded, ViewError} from '../api';
import {findingLabel, findingSubjectIsTask} from '../actions';

export const NODE_LABEL: Record<string, string> = {
  'ritual-execution': 'Ejecución',
  'ritual-testing': 'Pruebas',
  'ritual-closeout': 'Cierre',
};

/** El botón global "Apuntar" de la cabecera: App provee qué hace. */
export const ApuntarContext = createContext<(() => void) | null>(null);

/** Cabecera de pantalla con el marco de las plantillas (LayoutHeader con divisor, título nivel 1 y acciones a la derecha). */
export function ScreenHeader({title, hint, actions}: {title: string; hint: string; actions?: ReactNode}) {
  const apuntar = useContext(ApuntarContext);
  return (
    <LayoutHeader hasDivider>
      <HStack gap={3} vAlign="center" wrap="wrap">
        <StackItem size="fill">
          <VStack gap={0.5}>
            <Heading level={1}>{title}</Heading>
            <Text type="supporting" color="secondary">{hint}</Text>
          </VStack>
        </StackItem>
        {actions}
        {apuntar && <Button label="Apuntar" variant="secondary" size="sm" onClick={apuntar} />}
      </HStack>
    </LayoutHeader>
  );
}

export function Page({title, hint, actions, children}: {title: string; hint: string; actions?: ReactNode; children: ReactNode}) {
  return (
    <Layout
      height="fill"
      header={<ScreenHeader title={title} hint={hint} actions={actions} />}
      content={<LayoutContent role="main" padding={6}>{children}</LayoutContent>}
    />
  );
}

/**
 * Marco de la plantilla incident-console: cabecera, lista a ancho completo y un inspector a la derecha
 * con divisor arrastrable; en pantallas angostas el inspector se abre como BottomSheet.
 */
export function SplitPage({title, hint, actions, children, inspector, selectedId, onClose, inspectorLabel, emptyTitle, emptyDescription}: {
  title: string; hint: string; actions?: ReactNode; children: ReactNode; inspector: ReactNode | null;
  selectedId: string | null; onClose: () => void; inspectorLabel: string; emptyTitle: string; emptyDescription: string;
}) {
  const isNarrow = useMediaQuery('(max-width: 1024px)');
  const panel = useResizable({defaultSize: 420, minSize: 340, maxSize: 640});
  return (
    <Layout
      height="fill"
      header={<ScreenHeader title={title} hint={hint} actions={actions} />}
      content={
        <LayoutContent role="main" padding={0}>
          {children}
          {isNarrow && inspector && (
            <BottomSheet isOpen={selectedId !== null} onOpenChange={(open: boolean) => { if (!open) onClose(); }} label={inspectorLabel} padding={4}>
              {inspector}
            </BottomSheet>
          )}
        </LayoutContent>
      }
      end={
        isNarrow ? undefined : (
          <>
            <ResizeHandle direction="horizontal" hasDivider isAlwaysVisible={false} resizable={panel.props} label="Cambiar el ancho del detalle" />
            <LayoutPanel width={panel.size} padding={0} role="complementary" label={inspectorLabel}>
              {inspector ? <VStack gap={4} padding={4}>{inspector}</VStack> : (
                <EmptyState title={emptyTitle} description={emptyDescription} icon={<Icon icon={InboxIcon} size="lg" />} isCompact />
              )}
            </LayoutPanel>
          </>
        )
      }
    />
  );
}

/** Carga, error o contenido; mientras llega el dato, Skeleton de Astryx. */
export function Loading<T>({state, children}: {state: Loaded<T>; children: (data: T) => ReactNode}) {
  if (state.error) return <EmptyState isCompact title="No se pudo leer la vista" description={state.error} />;
  if (state.loading || !state.data) {
    return (
      <VStack gap={2} padding={6}>
        <Skeleton height={20} width="60%" />
        <Skeleton height={16} />
        <Skeleton height={16} width="80%" />
      </VStack>
    );
  }
  return <>{children(state.data)}</>;
}

export function Section({title, children}: {title: string; children: ReactNode}) {
  return (
    <VStack gap={2}>
      <Text weight="semibold">{title}</Text>
      {children}
    </VStack>
  );
}

export function Prose({text}: {text?: string}) {
  return text ? <Text style={{whiteSpace: 'pre-wrap'}}>{text}</Text> : <Text color="secondary">—</Text>;
}

export function List({items}: {items: string[]}) {
  if (items.length === 0) return <Text color="secondary">—</Text>;
  return (
    <VStack gap={1}>
      {items.map(item => (
        <Text key={item} size="sm" style={{fontFamily: 'monospace', wordBreak: 'break-all'}}>{item}</Text>
      ))}
    </VStack>
  );
}

/** Enlace externo (Workbench/Inspect) en nueva pestaña, como los del shell vanilla. */
export function ExtLink({href, children}: {href: string; children: string}) {
  return <Link href={href} target="_blank" rel="noopener">{children}</Link>;
}

/** Confirmación previa a una escritura (advance/ack/promote): el diálogo del vanilla, en Astryx. */
export function ConfirmDialog({open, title, body, okLabel, onCancel, onOk}: {open: boolean; title: string; body: string; okLabel: string; onCancel: () => void; onOk: () => void}) {
  return (
    <Dialog isOpen={open} onOpenChange={(v: boolean) => { if (!v) onCancel(); }} width={440}>
      <VStack gap={3} padding={2}>
        <Text weight="semibold">{title}</Text>
        <Text size="sm">{body}</Text>
        <HStack gap={2}>
          <span style={{flex: 1}} />
          <Button label="Cancelar" variant="secondary" onClick={onCancel} />
          <Button label={okLabel} onClick={onOk} />
        </HStack>
      </VStack>
    </Dialog>
  );
}

/** Referencias que no resuelven en una vista (errores con causa), como `referenceNotice` del vanilla. */
export function ReferenceNotice({errors, label}: {errors?: ViewError[]; label: string}) {
  if (!errors?.length) return null;
  return (
    <Card padding={3}>
      <VStack gap={1}>
        <Text weight="semibold">{errors.length} {errors.length === 1 ? 'referencia no resuelve' : 'referencias no resuelven'} en {label}</Text>
        {errors.map((item, i) => (
          <Text key={i} size="sm" color="secondary" style={{fontFamily: 'monospace'}}>{item.reference}{item.task ? ` (${item.task})` : ''}: {item.cause}</Text>
        ))}
      </VStack>
    </Card>
  );
}

/** Gates con condición y findings (nivel, código, qué), como las cajas del inspector vanilla. */
export function GateBoxes({task}: {task: TaskCard}) {
  if (!task.gates.length) return <Text color="secondary">No hay transiciones que salgan de este nodo.</Text>;
  return (
    <VStack gap={2}>
      {task.gates.map(gate => (
        <Card key={gate.relation_type} padding={3}>
          <VStack gap={1}>
            <HStack gap={2} wrap="wrap">
              <Badge label={gate.holds ? 'se cumple' : 'pendiente'} variant={gate.holds ? 'success' : 'warning'} />
              <Text size="sm">{gate.relation_type} → {NODE_LABEL[gate.target] ?? gate.target}</Text>
            </HStack>
            <Text size="sm" color="secondary">Condición: {gate.condition || 'sin condición'}</Text>
            {(gate.findings ?? []).map((finding, i) => (
              <Text key={i} size="sm" color="secondary">
                <Badge label={findingLabel(finding.level)} variant={finding.level === 'error' ? 'error' : 'neutral'} />{' '}
                <span style={{fontFamily: 'monospace'}}>{finding.code}</span>
                {!findingSubjectIsTask(finding.subject, task.id) && <> <span style={{fontFamily: 'monospace'}}>{finding.subject}</span></>} {finding.what ?? ''}
              </Text>
            ))}
          </VStack>
        </Card>
      ))}
    </VStack>
  );
}

/** Píldoras de la tarea (qué / cuándo / cómo no), agrupando las del Board aparte. */
export function PillList({task}: {task: TaskCard}) {
  if (!task.pills.length) return <Text color="secondary">Sin pills enlazadas.</Text>;
  const render = (pill: TaskCard['pills'][number]) => (
    <Card key={pill.id} padding={3}>
      <VStack gap={1}>
        <Text size="sm" weight="semibold" style={{fontFamily: 'monospace'}}>{pill.id}</Text>
        <Text size="sm">{pill.title}</Text>
        {pill.what && <Text size="sm" color="secondary">qué: {pill.what}</Text>}
        {pill.when && <Text size="sm" color="secondary">cuándo: {pill.when}</Text>}
        {pill.how_not && <Text size="sm" color="secondary">cómo no: {pill.how_not}</Text>}
      </VStack>
    </Card>
  );
  const boardPills = task.pills.filter(p => p.source === 'board');
  return (
    <VStack gap={2}>
      {task.pills.filter(p => p.source !== 'board').map(render)}
      {boardPills.length > 0 && <Text size="sm" color="secondary">{boardPills.length} pills del Board:</Text>}
      {boardPills.map(render)}
    </VStack>
  );
}

/** Átomos enlazados: id, pregunta, título y respuesta (conocimiento durable). */
export function AtomList({task}: {task: TaskCard}) {
  if (!task.atoms.length) return <Text color="secondary">Sin átomos enlazados.</Text>;
  return (
    <VStack gap={2}>
      {task.atoms.map(atom => (
        <Card key={atom.id} padding={3}>
          <VStack gap={1}>
            <Text size="sm" weight="semibold" style={{fontFamily: 'monospace'}}>{`[[${atom.id}]]`}</Text>
            {atom.question && <Text size="sm" color="secondary">{atom.question}</Text>}
            <Text size="sm" weight="semibold">{atom.title}</Text>
            {atom.answer && <Prose text={atom.answer} />}
          </VStack>
        </Card>
      ))}
    </VStack>
  );
}

/** Mensaje de una escritura (advance/ack/promote): éxito o el error de deskops. */
export function ActionStatus({status}: {status: {kind: 'pending' | 'ok' | 'error'; message: string} | null}) {
  if (!status) return null;
  return (
    <Card padding={3}>
      <Text color={status.kind === 'error' ? undefined : 'secondary'} role={status.kind === 'error' ? 'alert' : 'status'}>
        {status.message}
      </Text>
    </Card>
  );
}
