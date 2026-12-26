import { cva } from "class-variance-authority";

// the ring comes from the class of another library; the font URL gets its display from the template
export const button = cva("cn-button inline-flex outline-none");
export const fontUrl = (name: string) => `https://fonts.googleapis.com/css2?family=${name}:wght@400&display=swap`;

export function Swatch() {
  return <div className="bg-card rounded-lg p-4">Plain surface</div>;
}
