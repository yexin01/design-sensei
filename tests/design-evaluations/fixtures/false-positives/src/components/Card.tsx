import { cva } from "class-variance-authority";

export const button = cva("inline-flex min-h-11 items-center rounded-md px-4 transition-colors outline-none focus-visible:ring-2", {
  variants: { tone: { solid: "bg-slate-900 text-white", quiet: "bg-white text-slate-700" } },
});

export function Card({ title, children }: React.PropsWithChildren<{ title: string }>) {
  return (
    <article className="bg-white p-6 motion-safe:animate-bounce">
      <h3 className="text-slate-900">{title}</h3>
      <div className="text-slate-600">{children}</div>
      <span className="h-4 w-4 animate-spin" role="status" aria-label="Loading" />
    </article>
  );
}
