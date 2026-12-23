import { PageHeader, type PageHeaderProps } from "@resana/ui/page-header";
import { AppLink } from "./app-link";
import { ProductFigure } from "./product-figure";
import type { SceneName } from "./scenes";

/** The head of a main section: its title, what can be done there, and its scene. */
export function Intro({ scene, ...header }: PageHeaderProps & { scene: SceneName }) {
  return (
    <div className="workspace-intro section-intro">
      <PageHeader {...header} />
      <ProductFigure panel scene={scene} />
    </div>
  );
}

/** The head of one record, with the way back. */
export function Head({ back, ...header }: Omit<PageHeaderProps, "breadcrumbs"> & { back: { label: string; href: string } }) {
  return (
    <PageHeader
      {...header}
      breadcrumbs={[{ label: back.label, href: back.href }, { label: header.title }]}
      renderLink={(crumb, children) => (
        <AppLink href={crumb.href} className="rounded-sm hover:text-fg">
          {children}
        </AppLink>
      )}
    />
  );
}
