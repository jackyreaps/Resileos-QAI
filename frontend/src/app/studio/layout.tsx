import { StudioChrome } from "@/components/studio/studio-chrome";

export default function StudioLayout({
  children,
  sidebar,
  panels,
  inspector,
}: {
  children: React.ReactNode;
  sidebar: React.ReactNode;
  panels: React.ReactNode;
  inspector: React.ReactNode;
}) {
  return (
    <StudioChrome sidebar={sidebar} panels={panels} inspector={inspector}>
      {children}
    </StudioChrome>
  );
}
