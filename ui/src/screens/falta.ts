// Lo que falta para cerrar una tarea, dicho en palabras, a partir de gates[] y closeout.evidence[].
import type {Card} from '../api';
import {NODE_LABEL} from './shared';

const EVIDENCE_LABEL: Record<string, string> = {tests: 'tests', commit: 'commit', atom: 'átomo', materialization: 'materialización'};

/** Quita los textos guía de la plantilla (`_Describe the concrete result…_`) y deja la prosa real. */
export function cleanMd(text?: string | null): string {
  return (text ?? '')
    .split('\n')
    .filter(line => !/^_[^_].*[^_]_$/.test(line.trim()))
    .join('\n')
    .trim();
}

/** Primera frase legible de un texto, acotada. */
export function oneLine(text?: string | null, max = 160): string {
  const flat = cleanMd(text).replace(/\s+/g, ' ');
  return flat.length > max ? `${flat.slice(0, max - 1).trimEnd()}…` : flat;
}

export type Falta = {text: string; kind: 'gate' | 'evidence'};

export function faltaItems(task: Pick<Card, 'gates' | 'closeout'>): Falta[] {
  const out: Falta[] = [];
  for (const gate of task.gates) {
    if (gate.holds) continue;
    const target = NODE_LABEL[gate.target] ?? gate.target.split('/').pop() ?? gate.target;
    const why = gate.summary || (gate.findings ?? []).map(f => (f.what ?? '').split(' | ')[0]).find(Boolean) || gate.condition;
    out.push({kind: 'gate', text: why ? `Para pasar a ${target}: ${why}` : `Aún no puede pasar a ${target}`});
  }
  for (const item of task.closeout?.evidence ?? []) {
    if (item.state === 'holds') continue;
    const name = EVIDENCE_LABEL[item.gate] ?? item.gate;
    out.push({kind: 'evidence', text: item.state === 'failing' ? `Falla la evidencia de ${name}` : `Falta evidencia de ${name}`});
  }
  return out;
}
