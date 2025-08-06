import { Card, CardContent } from "@/components/ui/card";
import { CheckCircle, AlertTriangle, Loader2 } from "lucide-react";

interface PhoenixHeaderProps {
  violationCount: number;
  isLoading?: boolean;
  violationTypes?: { [key: string]: number };
}

export function PhoenixHeader({ violationCount, isLoading, violationTypes }: PhoenixHeaderProps) {
  const getStatusColor = () => {
    if (isLoading) return "text-warning";
    return violationCount === 0 ? "text-success" : "text-destructive";
  };

  const getStatusIcon = () => {
    if (isLoading) return <Loader2 className="h-4 w-4 animate-spin" />;
    return violationCount === 0 ? 
      <CheckCircle className="h-4 w-4" /> : 
      <AlertTriangle className="h-4 w-4" />;
  };

  const getStatusMessage = () => {
    if (isLoading) return "Analyzing data quality...";
    if (violationCount === 0) return "All constraints satisfied";
    
    if (violationTypes && Object.keys(violationTypes).length > 0) {
      const types = Object.entries(violationTypes)
        .map(([type, count]) => `${count} ${type}`)
        .join(', ');
      return `${violationCount} violation${violationCount > 1 ? 's' : ''} found: ${types}`;
    }
    
    return `${violationCount} violation${violationCount > 1 ? 's' : ''} detected`;
  };

  return (
    <div className="space-y-6 mb-8">
      <div className="text-center space-y-2">
        <h1 className="text-4xl font-bold bg-gradient-to-r from-primary to-accent bg-clip-text text-transparent">
          PHOENIX
        </h1>
        <p className="text-muted-foreground text-lg">
          Proposing Human-in-the-loop Ontology Enhancement through NLP-driven Interactive eXplanation
        </p>
      </div>
      
      <Card className="bg-gradient-to-r from-background to-muted/30 border-primary/20">
        <CardContent className="flex items-center justify-center p-6">
          <div className="flex items-center gap-3">
            <div className={getStatusColor()}>
              {getStatusIcon()}
            </div>
            <div className="text-center">
              <div className="font-semibold text-lg">Data Quality Status</div>
              <div className={`text-sm ${getStatusColor()}`}>
                {getStatusMessage()}
              </div>
            </div>
          </div>
        </CardContent>
      </Card>
    </div>
  );
}