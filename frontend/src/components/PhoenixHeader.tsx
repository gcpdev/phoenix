import { Settings } from "lucide-react";
import { Button } from "./ui/button";

interface PhoenixHeaderProps {
  onSettingsClick: () => void;
}

export function PhoenixHeader({ onSettingsClick }: PhoenixHeaderProps) {
  return (
    <div className="space-y-6 mb-8 relative">
      <Button 
        variant="outline" 
        size="icon" 
        className="absolute top-0 right-0"
        onClick={onSettingsClick}
      >
        <Settings className="h-4 w-4" />
      </Button>
      <div className="text-center space-y-2">
        <div className="flex items-center justify-center gap-4">
          <img src="/phoenix-logo.svg" alt="Phoenix Logo" className="h-12 w-12" />
          <h1 className="text-5xl font-bold bg-gradient-to-r from-primary to-accent bg-clip-text text-transparent">
            PHOENIX
          </h1>
        </div>
        <p className="text-muted-foreground text-lg">
          Proposing Human-in-the-loop Ontology Enhancement through NLP-driven Interactive eXplanation
        </p>
      </div>
    </div>
  );
}