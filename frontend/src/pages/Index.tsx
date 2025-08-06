import { PhoenixHeader } from "@/components/PhoenixHeader";
import { ViolationCard } from "@/components/ViolationCard";
import { FileUploadSection } from "@/components/FileUploadSection";
import { ValidationResultsAccordion } from "@/components/ValidationResultsAccordion";
import { usePhoenixApi } from "@/hooks/usePhoenixApi";
import { Button } from "@/components/ui/button";
import { RefreshCw, Database, ArrowDown } from "lucide-react";
import { Alert, AlertDescription } from "@/components/ui/alert";
import { Separator } from "@/components/ui/separator";
import { useRef } from "react";

const Index = () => {
  const { violations, isLoading, error, hasValidated, validateData, executeRepair, resolvedViolations, violationTypes, currentDataGraph, resultsTimestamp, logUserAction } = usePhoenixApi();
  const violationRefs = useRef<(HTMLDivElement | null)[]>([]);

  const handleValidate = async (dataGraph: string, shapesGraph: string) => {
    await validateData(dataGraph, shapesGraph);
  };

  const handleExecuteRepair = async (query: string, focusNode: string) => {
    // The new API doesn't need focusNode, just the query
    await executeRepair(query);
  };

  const handleRefresh = async () => {
    // For refresh, we need to re-validate with the current data
    // This will use the stored currentDataGraph from the hook
    await validateData();
  };

  const handleViolationClick = (index: number) => {
    const element = violationRefs.current[index];
    if (element) {
      element.scrollIntoView({ behavior: 'smooth', block: 'center' });
      // Add a brief highlight effect
      element.classList.add('ring-2', 'ring-primary', 'ring-opacity-50');
      setTimeout(() => {
        element.classList.remove('ring-2', 'ring-primary', 'ring-opacity-50');
      }, 2000);
    }
  };

  return (
    <div className="min-h-screen bg-background">
      <div className="container mx-auto px-4 py-8 max-w-4xl">
        <PhoenixHeader 
          violationCount={violations.filter(v => !resolvedViolations.has(v.violation_details.focus_node)).length} 
          isLoading={isLoading} 
          violationTypes={violationTypes}
        />

        {error && (
          <Alert className="mb-6 border-warning">
            <Database className="h-4 w-4" />
            <AlertDescription>
              Unable to connect to PHOENIX backend API. Showing mock data for demonstration.
              <br />
              <span className="text-sm text-muted-foreground">
                Expected API endpoint: http://127.0.0.1:5000
              </span>
            </AlertDescription>
          </Alert>
        )}

        {/* File Upload Section - Always visible */}
        <FileUploadSection onValidate={handleValidate} isValidating={isLoading} />

        {/* Results Section - Only visible after validation */}
        {hasValidated && (
          <>
            <Separator className="my-8" />
            
            <div className="flex items-center justify-between mb-6">
              <div className="flex items-center gap-3">
                <ArrowDown className="h-5 w-5 text-muted-foreground" />
                <h2 className="text-xl font-semibold">
                  Validation Results
                </h2>
              </div>
              
              <Button
                variant="outline"
                onClick={handleRefresh}
                disabled={isLoading}
                className="flex items-center gap-2"
              >
                <RefreshCw className={`h-4 w-4 ${isLoading ? "animate-spin" : ""}`} />
                {isLoading ? "Validating..." : "Re-validate"}
              </Button>
            </div>

            {violations.length > 0 ? (
              <>
                {/* Accordion Summary */}
                <div className="mb-8">
                  <ValidationResultsAccordion
                    violations={violations}
                    resolvedViolations={resolvedViolations}
                    violationTypes={violationTypes}
                    onViolationClick={handleViolationClick}
                  />
                </div>

                {/* Detailed Cards */}
                <div className="space-y-4">
                  <h3 className="text-lg font-semibold text-muted-foreground mb-4">Detailed Results</h3>
                  {violations.map((violation, index) => (
                    <div
                      key={`${violation.violation_details.focus_node}-${index}`}
                      ref={(el) => (violationRefs.current[index] = el)}
                      className="transition-all duration-300"
                    >
                      <ViolationCard
                        violation={violation}
                        onExecuteRepair={handleExecuteRepair}
                        isResolved={resolvedViolations.has(violation.violation_details.focus_node)}
                        dataGraph={currentDataGraph}
                        resultsTimestamp={resultsTimestamp}
                        logUserAction={logUserAction}
                      />
                    </div>
                  ))}
                </div>
              </>
            ) : (
              <div className="text-center py-12">
                <div className="mx-auto w-16 h-16 bg-success/10 rounded-full flex items-center justify-center mb-4">
                  <Database className="h-8 w-8 text-success" />
                </div>
                <h3 className="text-lg font-semibold mb-2">Data Quality Validated</h3>
                <p className="text-muted-foreground">
                  Your knowledge graph meets all SHACL constraints. No violations detected.
                </p>
              </div>
            )}
          </>
        )}
      </div>
    </div>
  );
};

export default Index;
