"use client";

import { Button } from "@resana/ui/button";
import { Input } from "@resana/ui/input";
import { SectionTitle } from "@resana/ui/section-title";
import { NativeSelect } from "@resana/ui/select";
import { ArrowDown, ArrowUp, Plus, Save, Trash2 } from "lucide-react";
import { useLocale, useTranslations } from "next-intl";
import { type ReactNode, useRef, useState } from "react";
import { savePipeline } from "@/lib/mutations";
import { KINDS, type Lane, laneName, MAX_FIELDS, MAX_LANES, type OwnField, TONES } from "@/lib/pipeline";
import { STAGES } from "@/lib/stages";
import { ActionForm, SubmitButton } from "./action-form";

/** A row that is new has no key yet; `row` only tells React and the labels which one is which. */
type Draft<T extends { key: string }> = Omit<T, "key"> & { key?: string; row: string };

const moved = <T,>(rows: T[], from: number, to: number) => {
  const next = [...rows];
  next.splice(to, 0, ...next.splice(from, 1));
  return next;
};

function Row({ label, first, last, stuck, onMove, onRemove, children }: { label: string; first: boolean; last: boolean; stuck?: string; onMove: (by: number) => void; onRemove: () => void; children: ReactNode }) {
  const t = useTranslations("pipeline");
  return (
    <li className="grid items-end gap-3 py-4 first:pt-0 sm:grid-cols-[minmax(0,1fr)_auto]">
      <div className="grid gap-3 sm:grid-cols-3">{children}</div>
      <div className="flex gap-1">
        <Button type="button" variant="ghost" size="icon" disabled={first} aria-label={t("up", { name: label })} onClick={() => onMove(-1)}>
          <ArrowUp aria-hidden />
        </Button>
        <Button type="button" variant="ghost" size="icon" disabled={last} aria-label={t("down", { name: label })} onClick={() => onMove(1)}>
          <ArrowDown aria-hidden />
        </Button>
        <Button type="button" variant="ghost" size="icon" disabled={Boolean(stuck)} title={stuck} aria-label={t("remove", { name: label })} onClick={onRemove}>
          <Trash2 aria-hidden />
        </Button>
      </div>
    </li>
  );
}

function Labelled({ label, children }: { label: string; children: ReactNode }) {
  return (
    <label className="grid gap-1.5 text-sm font-medium">
      {label}
      {children}
    </label>
  );
}

const card = "rounded-card border border-line bg-surface p-5";

/** Lanes, their colour and order, and the fields of every card. Nothing changes until it is saved. */
export function PipelineEditor({ board }: { board: { lanes: Lane[]; fields: OwnField[]; version: number } }) {
  const t = useTranslations("pipeline");
  const names = useTranslations("tracker");
  const separator = useLocale() === "en" ? "," : "،";
  const count = useRef(0);
  const fresh = () => `new-${++count.current}`;
  const [lanes, setLanes] = useState<Draft<Lane>[]>(() => board.lanes.map((lane) => ({ ...lane, row: lane.key })));
  const [fields, setFields] = useState<Draft<OwnField>[]>(() => board.fields.map((field) => ({ ...field, row: field.key })));
  const lane = (row: string, change: Partial<Lane>) => setLanes(lanes.map((item) => (item.row === row ? { ...item, ...change } : item)));
  const field = (row: string, change: Partial<OwnField>) => setFields(fields.map((item) => (item.row === row ? { ...item, ...change } : item)));
  const sent = {
    lanes: lanes.map(({ key, name, tone, stage }) => ({ key, name: name?.trim() || null, tone, stage })),
    fields: fields.map(({ key, name, kind, options }) => ({ key, name, kind, options: kind === "choice" ? (options ?? []).map((option) => option.trim()).filter(Boolean) : [] })),
  };
  return (
    <ActionForm action={savePipeline} success={t("saved")} className="grid gap-5">
      <input type="hidden" name="version" value={board.version} />
      <input type="hidden" name="board" value={JSON.stringify(sent)} />
      <section className={card}>
        <SectionTitle className="font-semibold">{t("lanes")}</SectionTitle>
        <p className="mb-4 mt-1 text-sm text-muted">{t("lanesBody")}</p>
        <ol className="divide-y divide-line">
          {lanes.map((item, n) => {
            const shown = laneName(item, names) || t("newLane");
            const only = lanes.filter((other) => other.stage === item.stage).length === 1;
            return (
              <Row key={item.row} label={shown} first={n === 0} last={n === lanes.length - 1} stuck={only ? t("onlyLane") : undefined} onMove={(by) => setLanes(moved(lanes, n, n + by))} onRemove={() => setLanes(lanes.filter((other) => other.row !== item.row))}>
                <Labelled label={t("name")}>
                  <Input value={item.name ?? ""} required={item.key !== item.stage} maxLength={40} placeholder={names(`stage.${item.stage}`)} onChange={(event) => lane(item.row, { name: event.target.value })} />
                </Labelled>
                <Labelled label={t("stage")}>
                  <NativeSelect value={item.stage} disabled={Boolean(item.key)} onChange={(event) => lane(item.row, { stage: event.target.value as Lane["stage"] })}>
                    {STAGES.map((stage) => (
                      <option key={stage} value={stage}>
                        {names(`stage.${stage}`)}
                      </option>
                    ))}
                  </NativeSelect>
                </Labelled>
                <Labelled label={t("tone")}>
                  <NativeSelect value={item.tone} onChange={(event) => lane(item.row, { tone: event.target.value as Lane["tone"] })}>
                    {TONES.map((tone) => (
                      <option key={tone} value={tone}>
                        {t(`tones.${tone}`)}
                      </option>
                    ))}
                  </NativeSelect>
                </Labelled>
              </Row>
            );
          })}
        </ol>
        <Button type="button" variant="outline" className="mt-2" disabled={lanes.length >= MAX_LANES} onClick={() => setLanes([...lanes, { row: fresh(), name: "", tone: "neutral", stage: "interview" }])}>
          <Plus aria-hidden /> {t("addLane")}
        </Button>
      </section>
      <section className={card}>
        <SectionTitle className="font-semibold">{t("fields")}</SectionTitle>
        <p className="mb-4 mt-1 text-sm text-muted">{t("fieldsBody")}</p>
        <ol className="divide-y divide-line">
          {fields.map((item, n) => (
            <Row key={item.row} label={item.name || t("newField")} first={n === 0} last={n === fields.length - 1} onMove={(by) => setFields(moved(fields, n, n + by))} onRemove={() => setFields(fields.filter((other) => other.row !== item.row))}>
              <Labelled label={t("name")}>
                <Input value={item.name} required maxLength={40} onChange={(event) => field(item.row, { name: event.target.value })} />
              </Labelled>
              <Labelled label={t("kind")}>
                <NativeSelect value={item.kind} disabled={Boolean(item.key)} onChange={(event) => field(item.row, { kind: event.target.value as OwnField["kind"] })}>
                  {KINDS.map((kind) => (
                    <option key={kind} value={kind}>
                      {t(`kinds.${kind}`)}
                    </option>
                  ))}
                </NativeSelect>
              </Labelled>
              {item.kind === "choice" ? (
                <Labelled label={t("options")}>
                  <Input value={(item.options ?? []).join(separator)} required maxLength={400} placeholder={t("optionsHint")} onChange={(event) => field(item.row, { options: event.target.value.split(/[،,]/) })} />
                </Labelled>
              ) : null}
            </Row>
          ))}
        </ol>
        <Button type="button" variant="outline" className="mt-2" disabled={fields.length >= MAX_FIELDS} onClick={() => setFields([...fields, { row: fresh(), name: "", kind: "text", options: [] }])}>
          <Plus aria-hidden /> {t("addField")}
        </Button>
      </section>
      <SubmitButton className="justify-self-start">
        <Save aria-hidden /> {t("save")}
      </SubmitButton>
    </ActionForm>
  );
}
