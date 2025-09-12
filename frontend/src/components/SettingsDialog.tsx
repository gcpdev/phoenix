import { useState, useEffect } from "react";
import {
  Dialog,
  DialogContent,
  DialogHeader,
  DialogTitle,
  DialogFooter,
  DialogDescription,
} from "@/components/ui/dialog";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import {
  Select,
  SelectContent,
  SelectItem,
  SelectTrigger,
  SelectValue,
} from "@/components/ui/select";
import { useToast } from "@/hooks/use-toast";
import { Alert, AlertDescription } from "./ui/alert";
import { Terminal } from "lucide-react";

interface Settings {
  model: string;
  has_openai_key: boolean;
  has_gemini_key: boolean;
  has_anthropic_key: boolean;
}

  interface SettingsDialogProps {
  isOpen: boolean;
  onClose: () => void;
  onSave: (settings: Record<string, any>) => Promise<void>;
  fetchSettings: () => Promise<Settings>;
  restartServer: () => void;
}

const modelOptions = [
    "gemini/gemini-2.5-pro", 
    "gemini/gemini-2.5-flash", 
    "openai/gpt-5-2025-08-07", 
    "openai/gpt-5-nano-2025-08-07", 
    "openai/gpt-4.1-2025-04-14", 
    "anthropic/claude-opus-4-1-20250805", 
    "anthropic/claude-opus-4-20250514", 
    "anthropic/claude-sonnet-4-20250514"
];

export function SettingsDialog({ isOpen, onClose, onSave, fetchSettings, restartServer }: SettingsDialogProps) {
  const [model, setModel] = useState("");
  const [openaiApiKey, setOpenaiApiKey] = useState("");
  const [geminiApiKey, setGeminiApiKey] = useState("");
  const [anthropicApiKey, setAnthropicApiKey] = useState("");
  const [keyStatus, setKeyStatus] = useState({
    openai: false,
    gemini: false,
    anthropic: false,
  });
  const [isSaving, setIsSaving] = useState(false);
  const [needsRestart, setNeedsRestart] = useState(false);
  const { toast } = useToast();

  useEffect(() => {
    if (isOpen) {
      setNeedsRestart(false); // Reset on open
      const loadSettings = async () => {
        const settings = await fetchSettings();
        setModel(settings.model);
        setKeyStatus({
          openai: settings.has_openai_key,
          gemini: settings.has_gemini_key,
          anthropic: settings.has_anthropic_key,
        });
      };
      loadSettings();
    }
  }, [isOpen, fetchSettings]);

  const handleSave = async () => {
    setIsSaving(true);
    const settingsToSave: Record<string, any> = { model };
    if (openaiApiKey) settingsToSave.openai_api_key = openaiApiKey;
    if (geminiApiKey) settingsToSave.gemini_api_key = geminiApiKey;
    if (anthropicApiKey) settingsToSave.anthropic_api_key = anthropicApiKey;

    await onSave(settingsToSave);
    setIsSaving(false);
    toast({
      title: "Settings Saved",
      description: "The application is restarting to apply the new settings. Please wait...",
    });
    // Trigger the restart process in the parent component
    restartServer();
    onClose();
  };

  return (
    <Dialog open={isOpen} onOpenChange={onClose}>
      <DialogContent className="sm:max-w-[525px]">
        <DialogHeader>
          <DialogTitle>Application Settings</DialogTitle>
          <DialogDescription>
            Configure your API keys and select the model for generating explanations.
          </DialogDescription>
        </DialogHeader>
        <div className="grid gap-6 py-4">
          {/* Model Selection */}
          <div className="grid grid-cols-4 items-center gap-4">
            <Label htmlFor="model" className="text-right">Model</Label>
            <Select value={model} onValueChange={setModel}>
              <SelectTrigger className="col-span-3">
                <SelectValue placeholder="Select a model" />
              </SelectTrigger>
              <SelectContent>
                {modelOptions.map(option => (
                  <SelectItem key={option} value={option}>{option}</SelectItem>
                ))}
              </SelectContent>
            </Select>
          </div>

          {/* API Keys */}
          <div className="grid grid-cols-4 items-center gap-4">
            <Label htmlFor="openai-key" className="text-right">OpenAI Key</Label>
            <Input
              id="openai-key"
              type="password"
              value={openaiApiKey}
              onChange={(e) => setOpenaiApiKey(e.target.value)}
              placeholder={keyStatus.openai ? "Key is set" : "Enter your key"}
              className="col-span-3"
            />
          </div>
          <div className="grid grid-cols-4 items-center gap-4">
            <Label htmlFor="gemini-key" className="text-right">Gemini Key</Label>
            <Input
              id="gemini-key"
              type="password"
              value={geminiApiKey}
              onChange={(e) => setGeminiApiKey(e.target.value)}
              placeholder={keyStatus.gemini ? "Key is set" : "Enter your key"}
              className="col-span-3"
            />
          </div>
          <div className="grid grid-cols-4 items-center gap-4">
            <Label htmlFor="anthropic-key" className="text-right">Anthropic Key</Label>
            <Input
              id="anthropic-key"
              type="password"
              value={anthropicApiKey}
              onChange={(e) => setAnthropicApiKey(e.target.value)}
              placeholder={keyStatus.anthropic ? "Key is set" : "Enter your key"}
              className="col-span-3"
            />
          </div>
        </div>
        <DialogFooter>
          <Button onClick={handleSave} disabled={isSaving}>
            {isSaving ? "Saving..." : "Save and Restart"}
          </Button>
        </DialogFooter>
      </DialogContent>
    </Dialog>
  );
}
