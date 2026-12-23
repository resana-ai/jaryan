import { Alert } from "@resana/ui/alert";
import { FileText, Paperclip, Trash2 } from "lucide-react";
import { getLocale, getTranslations } from "next-intl/server";
import { api } from "@/lib/api/client";
import { unwrap } from "@/lib/api/server";
import { formatter } from "@/lib/format";
import { addFile, deleteFile } from "@/lib/mutations";
import { ActionButton } from "./action-form";
import { FileForm } from "./file-form";
import { Section } from "./parts";

/** The files of one card: the résumé that was sent, the offer letter. Core scans and keeps them. */
export async function CardFiles({ id, locked }: { id: string; locked: boolean }) {
  const t = await getTranslations("files");
  const f = formatter(await getLocale());
  const { ready, items } = unwrap(await (await api()).GET("/v1/me/tracker/{item_id}/files", { params: { path: { item_id: id } } }));
  if (locked && !items.length) return null;
  return (
    <Section Icon={Paperclip} title={t("title")} description={t("body")}>
      {items.length ? (
        <ul className="divide-y divide-line">
          {items.map((file) => (
            <li key={file.id} className="flex items-center gap-3 py-2 text-sm first:pt-0">
              <FileText aria-hidden className="size-5 shrink-0" />
              <div className="min-w-0 flex-1">
                <a href={`/api/files/${id}/${file.id}`} className="block truncate font-medium underline underline-offset-4">
                  <bdi>{file.name}</bdi>
                </a>
                <span className="text-muted">{f.list([t("size", { size: f.number(Math.max(1, Math.round(file.size / 1024))) }), f.date(file.created_at)])}</span>
              </div>
              <ActionButton
                action={deleteFile}
                fields={{ id, file: file.id }}
                success={t("deleted")}
                variant="ghost"
                size="sm"
                aria-label={t("delete", { name: file.name })}
                confirm={{ title: t("deleteTitle"), description: file.name, label: t("deleteYes"), tone: "danger" }}
              >
                <Trash2 aria-hidden />
              </ActionButton>
            </li>
          ))}
        </ul>
      ) : null}
      {locked ? null : ready ? <FileForm key={items.length} card={id} action={addFile} /> : <Alert>{t("off")}</Alert>}
    </Section>
  );
}
