import { useState, useEffect } from "react";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Button } from "@/components/ui/button";
import { Badge } from "@/components/ui/badge";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { Textarea } from "@/components/ui/textarea";
import { Dialog, DialogContent, DialogHeader, DialogTitle, DialogTrigger } from "@/components/ui/dialog";
import { Plus, Minus, Edit, AlertCircle, CheckCircle, X, Eye, Loader2 } from "lucide-react";
import { useToast } from "@/hooks/use-toast";
import { Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from "@/components/ui/select";
import { Checkbox } from "@/components/ui/checkbox";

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
  context?: any; // For extensibility
  allowed_values?: string[]; // For sh:in constraints
}

interface Violation {
  violation_details: ViolationDetails;
  repair_suggestion?: RepairSuggestion;
}

import { PatternInput } from './PatternInput';

interface ViolationCardProps {
  violation: Violation;
  onExecuteRepair: (query: string, focusNode: string) => Promise<void>;
  isResolved?: boolean;
  isVerifying?: boolean;
  dataGraph?: string;
  resultsTimestamp?: number | null;
  logUserAction?: (action: string, violation: Violation, details?: Record<string, any>) => Promise<void>;
}

export function ViolationCard({ violation, onExecuteRepair, isResolved = false, isVerifying = false, dataGraph = "", resultsTimestamp, logUserAction }: ViolationCardProps) {
  const [isExecuting, setIsExecuting] = useState(false);
  const [userInput, setUserInput] = useState("");
  const [isEditing, setIsEditing] = useState(false);
  const [editedQuery, setEditedQuery] = useState(violation.repair_suggestion?.proposed_repair?.query || "");
  const { toast } = useToast();

  const [selectedValuesToKeep, setSelectedValuesToKeep] = useState<string[]>([]);

  const vDetails = violation.violation_details;
  const rSuggestion = violation.repair_suggestion;

  const isMaxCountViolation = vDetails.constraint_id.includes("MaxCount");
  const maxCount = vDetails.context?.maxCount;
  const actualValues = vDetails.context?.actualValues || [];

  const isPatternViolation = vDetails.constraint_id.includes("Pattern");
  const pattern = vDetails.context?.pattern;
  const patternMessage = vDetails.context?.message;
  const exampleValue = vDetails.context?.exampleValue;

  const allowedValues = vDetails.allowed_values;
  const isShInViolation = Array.isArray(allowedValues) && allowedValues.length > 0;

  useEffect(() => {
    // Pre-select the first 'maxCount' values by default for a better user experience
    if (isMaxCountViolation && maxCount && actualValues.length > 0) {
      setSelectedValuesToKeep(actualValues.slice(0, maxCount));
    }
  }, [isMaxCountViolation, maxCount, actualValues]);

  const getConstraintType = (constraintId: string) => {
    if (constraintId.includes("MinCount")) return "Missing Required Property";
    if (constraintId.includes("MaxCount")) return "Too Many Values";
    if (constraintId.includes("Datatype")) return "Invalid Data Type";
    if (constraintId.includes("Pattern")) return "Invalid Format";
    if (constraintId.includes("InConstraint")) return "Value Not in Allowed List";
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
    let finalQuery = "";

    if (isMaxCountViolation) {
      const valuesToDelete = actualValues.filter(v => !selectedValuesToKeep.includes(v));
      if (valuesToDelete.length === 0) {
        toast({ title: "No Changes", description: "No values were selected for deletion." });
        setIsExecuting(false);
        return;
      }
      // Dynamically build the DELETE query
      const deleteClauses = valuesToDelete.map(value =>
        `<${vDetails.focus_node}> <${vDetails.property_path}> "${value}" .`
      ).join('\n');
      finalQuery = `DELETE DATA { ${deleteClauses} }`;
    } else {
      const baseQuery = isEditing ? editedQuery : (rSuggestion?.proposed_repair?.query || "");
      finalQuery = baseQuery.replace(/\$user_provided_value/g, `"${userInput}"`);
    }
    try {
      await onExecuteRepair(finalQuery, vDetails.focus_node);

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
    } catch (error: any) {
      toast({
        title: "Repair Failed",
        description: error.message || "Could not apply the repair.",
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

  return (
    <Card className={`p-6 space-y-4 relative ${isResolved ? "bg-success/5 border-success/30" : ""}`}>
      {isResolved && (
        <div className="absolute inset-0 bg-background/60 backdrop-blur-[1px] z-10 rounded-lg">
          <div className="flex items-center justify-center h-full">
            <div className="flex items-center gap-2 text-success font-semibold p-3 bg-success/10 rounded-md">
              <CheckCircle className="h-5 w-5" />
              <span>Violation Resolved</span>
            </div>
          </div>
        </div>
      )}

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
                    <Label>Full Record Definition:</Label>
                    <Textarea 
                      value={vDetails.context?.focusNodeDefinition || "No definition available."} 
                      readOnly 
                      className="min-h-[200px] font-mono text-xs bg-muted"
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
              <p className="text-sm">{rSuggestion?.explanation_natural_language || "No explanation available"}</p>
              {isPatternViolation && patternMessage && (
                <div className="mt-2 text-xs text-muted-foreground p-2 border-l-2 border-warning">
                  <span className="font-semibold">Required Format:</span> {patternMessage}
                </div>
              )}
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

                {isMaxCountViolation && maxCount === 1 && (
                  <div className="space-y-2">
                    <Label className="text-sm font-medium">Select the value to keep:</Label>
                    <Select onValueChange={(value) => setSelectedValuesToKeep([value])} defaultValue={selectedValuesToKeep[0]}>
                      <SelectTrigger><SelectValue placeholder="Choose the correct value..." /></SelectTrigger>
                      <SelectContent>
                        {actualValues.map(v => <SelectItem key={v} value={v}>{v}</SelectItem>)}
                      </SelectContent>
                    </Select>
                  </div>
                )}

                {isMaxCountViolation && maxCount > 1 && (
                  <div className="space-y-2">
                    <Label className="text-sm font-medium">Select up to {maxCount} values to keep:</Label>
                    <div className="space-y-2 p-3 border rounded-md">
                      {actualValues.map(v => (
                        <div key={v} className="flex items-center gap-2">
                          <Checkbox
                            id={v}
                            checked={selectedValuesToKeep.includes(v)}
                            onCheckedChange={(checked) => {
                              setSelectedValuesToKeep(prev =>
                                checked ? [...prev, v] : prev.filter(item => item !== v)
                              );
                            }}
                            disabled={selectedValuesToKeep.length >= maxCount && !selectedValuesToKeep.includes(v)}
                          />
                          <Label htmlFor={v} className="font-normal">{v}</Label>
                        </div>
                      ))}
                    </div>
                  </div>
                )}

                {isPatternViolation && pattern && (
                  <div className="space-y-2">
                    <Label className="text-sm font-medium">Enter the correct value:</Label>
                    <PatternInput
                      pattern={pattern}
                      value={userInput}
                      onChange={setUserInput}
                      placeholder={`e.g., ${exampleValue}`}
                    />
                  </div>
                )}

                {isShInViolation && (
                  <div className="space-y-2">
                    <Label className="text-sm font-medium">Select the correct value:</Label>
                    <Select onValueChange={(value) => setUserInput(value)} defaultValue={userInput}>
                      <SelectTrigger className="max-w-md"><SelectValue placeholder="Choose from the list of allowed values..." /></SelectTrigger>
                      <SelectContent>
                        {allowedValues.map(v => <SelectItem key={v} value={v}>{v}</SelectItem>)}
                      </SelectContent>
                    </Select>
                  </div>
                )}

                {needsUserInput && !isPatternViolation && !isShInViolation && (
                  <div className="space-y-2">
                    <Label htmlFor="repair-value" className="text-sm font-medium">Enter value to add:</Label>
                    <Input
                      id="repair-value"
                      value={userInput}
                      onChange={(e) => setUserInput(e.target.value)}
                      placeholder={`e.g., ${exampleValue || 'DefaultValue'}`}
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
          {isVerifying ? (
            <div className="flex items-center justify-center w-full p-2 bg-blue-500/10 text-blue-600 rounded-md">
              <Loader2 className="h-4 w-4 animate-spin mr-2" />
              Verifying repair...
            </div>
          ) : (
            <>
              <Button
                onClick={handleReject}
                variant="outline"
                disabled={isExecuting}
                className="flex items-center gap-2"
              >
                <X className="h-4 w-4" />
                Reject
              </Button>

              {!isMaxCountViolation &&
                <Button onClick={() => setIsEditing(!isEditing)}
                  variant="outline" disabled={isExecuting}
                  className="flex items-center gap-2"><Edit className="h-4 w-4" />
                  {isEditing ? "Cancel Edit" : "Edit Query"}
                </Button>
              }

              <Button
                onClick={handleAccept}
                disabled={isExecuting || (needsUserInput && !userInput.trim())}
                className="flex items-center gap-2"
              >
                <CheckCircle className="h-4 w-4" />
                {isExecuting ? "Applying..." : "Accept Fix"}
              </Button>
            </>
          )}
        </div>
      </CardContent>
    </Card>
  );
}