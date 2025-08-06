import { useState } from "react";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Button } from "@/components/ui/button";
import { Badge } from "@/components/ui/badge";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { Textarea } from "@/components/ui/textarea";
import { Dialog, DialogContent, DialogHeader, DialogTitle, DialogTrigger } from "@/components/ui/dialog";
import { Plus, Minus, Edit, AlertCircle, CheckCircle, X, Eye } from "lucide-react";
import { useToast } from "@/hooks/use-toast";

interface RepairSuggestion {
  explanation_natural_language: string;
  suggestion_natural_language: string;
  proposed_repair: {
    type: string;
    query: string;
  };
}

interface ViolationDetails {
  focus_node: string;
  property_path: string;
  constraint_id: string;
  value?: string;
}

interface Violation {
  violation_details: ViolationDetails;
  repair_suggestion?: RepairSuggestion;
}

interface ViolationCardProps {
  violation: Violation;
  onExecuteRepair: (query: string, focusNode: string) => Promise<void>;
  isResolved?: boolean;
  dataGraph?: string;
  resultsTimestamp?: number | null;
  logUserAction?: (action: string, violation: Violation, details?: Record<string, any>) => Promise<void>;
}

export function ViolationCard({ violation, onExecuteRepair, isResolved = false, dataGraph = "", resultsTimestamp, logUserAction }: ViolationCardProps) {
  const [isExecuting, setIsExecuting] = useState(false);
  const [userInput, setUserInput] = useState("");
  const [isEditing, setIsEditing] = useState(false);
  const [editedQuery, setEditedQuery] = useState(violation.repair_suggestion?.proposed_repair?.query || "");
  const { toast } = useToast();

  const getConstraintType = (constraintId: string) => {
    if (constraintId.includes("MinCount")) return "Missing Required Property";
    if (constraintId.includes("MaxCount")) return "Too Many Values";
    if (constraintId.includes("Datatype")) return "Invalid Data Type";
    if (constraintId.includes("Pattern")) return "Invalid Format";
    return "Constraint Violation";
  };

  const getActionType = (query: string) => {
    if (query.includes("INSERT")) return "ADD";
    if (query.includes("DELETE")) return "DELETE";
    return "MODIFY";
  };

  const getActionIcon = (action: string) => {
    switch (action) {
      case "ADD": return <Plus className="h-4 w-4" />;
      case "DELETE": return <Minus className="h-4 w-4" />;
      default: return <Edit className="h-4 w-4" />;
    }
  };

  const getActionColor = (action: string) => {
    switch (action) {
      case "ADD": return "bg-success/10 text-success border-success/20";
      case "DELETE": return "bg-amber-500/10 text-amber-700 border-amber-500/20 dark:text-amber-400";
      case "MODIFY": return "bg-warning/10 text-warning border-warning/20";
      default: return "bg-muted/10 text-muted-foreground border-muted/20";
    }
  };

  const formatNodeName = (uri: string) => {
    const parts = uri.split(/[#/]/);
    return parts[parts.length - 1] || uri;
  };

  const formatPropertyName = (uri: string) => {
    const parts = uri.split(/[#/]/);
    return parts[parts.length - 1] || uri;
  };

  const handleAccept = async () => {
    setIsExecuting(true);
    
    try {
      const baseQuery = isEditing ? editedQuery : (violation.repair_suggestion?.proposed_repair?.query || "");
      const finalQuery = baseQuery.replace(
        /\$user_provided_value/g, 
        userInput || "DefaultValue"
      );
      
      await onExecuteRepair(finalQuery, violation.violation_details.focus_node);
      
      // Log the successful repair action
      if (logUserAction) {
        const timeToFix = resultsTimestamp ? (Date.now() - resultsTimestamp) / 1000 : null;
        if (isEditing) {
          await logUserAction('AcceptEditedFix', violation, { 
            timeToFix_seconds: timeToFix,
            originalQuery: violation.repair_suggestion?.proposed_repair?.query, 
            editedQuery: editedQuery 
          });
        } else {
          await logUserAction('AcceptFix', violation, { timeToFix_seconds: timeToFix });
        }
      }
      
      toast({
        title: "Repair Applied",
        description: "The data quality violation has been successfully fixed.",
        variant: "default",
      });
    } catch (error) {
      toast({
        title: "Repair Failed",
        description: "Could not apply the repair. Please try again.",
        variant: "destructive",
      });
    } finally {
      setIsExecuting(false);
    }
  };

  const handleReject = async () => {
    // Log the reject action
    if (logUserAction) {
      await logUserAction('RejectFix', violation);
    }
    
    toast({
      title: "Repair Rejected",
      description: "The suggested repair has been rejected.",
      variant: "destructive",
    });
  };

  const getFocusNodeTriples = () => {
    if (!dataGraph) return "No data graph available";
    
    const focusNode = violation.violation_details.focus_node;
    const lines = dataGraph.split('\n');
    const relevantLines = lines.filter(line => 
      line.includes(focusNode) || 
      line.includes(focusNode.split('#')[1] || focusNode.split('/').pop() || '')
    );
    
    return relevantLines.length > 0 ? relevantLines.join('\n') : `No triples found for ${focusNode}`;
  };

  const query = violation.repair_suggestion?.proposed_repair?.query || "";
  const action = getActionType(query);
  const needsUserInput = query.includes("$user_provided_value");

  if (isResolved) {
    return (
      <Card className="p-6 border-success/30 bg-success/5">
        <CardContent className="p-0">
          <div className="flex items-center gap-3">
            <CheckCircle className="h-5 w-5 text-success" />
            <div>
              <div className="font-semibold text-success">Violation Resolved</div>
              <div className="text-sm text-muted-foreground">
                {formatNodeName(violation.violation_details.focus_node)} - {formatPropertyName(violation.violation_details.property_path || "N/A")}
              </div>
            </div>
          </div>
        </CardContent>
      </Card>
    );
  }

  return (
    <Card className="p-6 space-y-4">
      <CardHeader className="p-0">
        <CardTitle className="flex items-start justify-between">
          <div>
            <div className="text-lg font-semibold text-foreground flex items-center gap-2">
              {formatNodeName(violation.violation_details.focus_node)}
              <Dialog>
                <DialogTrigger asChild>
                  <Button variant="ghost" size="sm" className="h-6 w-6 p-0">
                    <Eye className="h-3 w-3" />
                  </Button>
                </DialogTrigger>
                <DialogContent className="max-w-2xl">
                  <DialogHeader>
                    <DialogTitle>Focus Node Details</DialogTitle>
                  </DialogHeader>
                  <div className="space-y-2">
                    <Label>Related Triples:</Label>
                    <Textarea 
                      value={getFocusNodeTriples()} 
                      readOnly 
                      className="min-h-[200px] font-mono text-xs"
                    />
                  </div>
                </DialogContent>
              </Dialog>
            </div>
            <div className="text-sm text-muted-foreground mt-1">
              Property: {formatPropertyName(violation.violation_details.property_path || "N/A")}
            </div>
          </div>
          <Badge variant="outline" className="ml-4">
            {getConstraintType(violation.violation_details.constraint_id)}
          </Badge>
        </CardTitle>
      </CardHeader>

      <CardContent className="p-0 space-y-4">
        <div className="space-y-3">
          <div className="flex items-start gap-3 p-3 rounded-lg bg-muted/50">
            <AlertCircle className="h-4 w-4 text-warning mt-0.5 flex-shrink-0" />
            <div>
              <p className="text-sm font-medium text-muted-foreground mb-1">Problem Explanation</p>
              <p className="text-sm">{violation.repair_suggestion?.explanation_natural_language || "No explanation available"}</p>
            </div>
          </div>

          <div className="flex items-start gap-3 p-3 rounded-lg bg-accent/10">
            <CheckCircle className="h-4 w-4 text-accent mt-0.5 flex-shrink-0" />
            <div className="flex-1">
              <p className="text-sm font-medium text-muted-foreground mb-2">Suggested Solution</p>
              <p className="text-sm mb-3">{violation.repair_suggestion?.suggestion_natural_language || "No suggestion available"}</p>
              
              <div className="space-y-3">
                <div className="flex items-center gap-2">
                  <Badge 
                    className={`flex items-center gap-1 ${getActionColor(action)}`}
                  >
                    {getActionIcon(action)}
                    {action}
                  </Badge>
                  <span className="text-sm text-muted-foreground">
                    {formatPropertyName(violation.violation_details.property_path || "")}
                  </span>
                </div>

                {needsUserInput && (
                  <div className="space-y-2">
                    <Label htmlFor="repair-value" className="text-sm font-medium">
                      Enter value to add:
                    </Label>
                    <Input
                      id="repair-value"
                      value={userInput}
                      onChange={(e) => setUserInput(e.target.value)}
                      placeholder="Enter the required value..."
                      className="max-w-md"
                    />
                  </div>
                )}

                {violation.violation_details.value && action === "DELETE" && (
                  <div className="space-y-2">
                    <Label className="text-sm font-medium">Value to remove:</Label>
                    <div className="p-2 bg-destructive/10 rounded border border-destructive/20">
                      <code className="text-sm">{violation.violation_details.value}</code>
                    </div>
                  </div>
                )}
              </div>
            </div>
          </div>
        </div>

        {isEditing && (
          <div className="space-y-2 p-3 border rounded-lg bg-muted/30">
            <Label>Edit SPARQL Query:</Label>
            <Textarea
              value={editedQuery}
              onChange={(e) => setEditedQuery(e.target.value)}
              className="font-mono text-xs min-h-[100px]"
            />
          </div>
        )}

        <div className="flex flex-col sm:flex-row gap-2 pt-4">
          <Button
            onClick={handleReject}
            variant="outline"
            disabled={isExecuting}
            className="flex items-center gap-2"
          >
            <X className="h-4 w-4" />
            Reject
          </Button>
          
          <Button
            onClick={() => setIsEditing(!isEditing)}
            variant="outline"
            disabled={isExecuting}
            className="flex items-center gap-2"
          >
            <Edit className="h-4 w-4" />
            {isEditing ? "Cancel Edit" : "Edit & Accept"}
          </Button>
          
          <Button
            onClick={handleAccept}
            disabled={isExecuting || (action === "ADD" && !userInput.trim())}
            className="flex items-center gap-2"
          >
            <CheckCircle className="h-4 w-4" />
            {isExecuting ? "Applying..." : "Accept Fix"}
          </Button>
        </div>
      </CardContent>
    </Card>
  );
}