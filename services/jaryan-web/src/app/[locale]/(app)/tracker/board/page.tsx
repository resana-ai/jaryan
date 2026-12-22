import { RotateCcw } from "lucide-react";
import { getTranslations } from "next-intl/server";
import { ActionButton, Fresh } from "@/components/action-form";
import { Head } from "@/components/intro";
import { PipelineEditor } from "@/components/pipeline-editor";
import { api } from "@/lib/api/client";
import { unwrap } from "@/lib/api/server";
import { resetPipeline } from "@/lib/mutations";
import { pageLocale, type PageProps, titled } from "@/lib/page";

export const generateMetadata = titled("pipeline");

/** The person's own board: lanes, colours and fields. */
export default async function BoardPage({ params }: PageProps) {
  await pageLocale(params);
  const t = await getTranslations("pipeline");
  const back = await getTranslations("tracker");
  const board = unwrap(await (await api()).GET("/v1/me/pipeline"));
  return (
    <div className="mx-auto max-w-4xl">
      <Head
        back={{ label: back("title"), href: "/tracker" }}
        title={t("title")}
        description={t("description")}
        actions={
          board.version ? (
            <ActionButton action={resetPipeline} variant="outline" success={t("resetDone")} confirm={{ title: t("resetTitle"), description: t("resetBody"), label: t("reset"), tone: "danger" }}>
              <RotateCcw aria-hidden /> {t("reset")}
            </ActionButton>
          ) : undefined
        }
      />
      <Fresh>
        <PipelineEditor key={board.version} board={board} />
      </Fresh>
    </div>
  );
}
