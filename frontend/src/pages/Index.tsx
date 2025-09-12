import { PhoenixHeader } from "@/components/PhoenixHeader";
import { ViolationCard } from "@/components/ViolationCard";
import { FileUploadSection } from "@/components/FileUploadSection";
import { ValidationResultsAccordion } from "@/components/ValidationResultsAccordion";
import { SettingsDialog } from "@/components/SettingsDialog";
import { usePhoenixApi } from "@/hooks/usePhoenixApi";
import { Button } from "@/components/ui/button";
import { RefreshCw, Database, ArrowDown, Loader2, Trash2 } from "lucide-react";
import {
  AlertDialog, AlertDialogAction, AlertDialogCancel, AlertDialogContent, AlertDialogDescription, AlertDialogFooter, AlertDialogHeader,
  AlertDialogTitle, AlertDialogTrigger
} from "@/components/ui/alert-dialog";
import { Tooltip, TooltipContent, TooltipProvider, TooltipTrigger } from "@/components/ui/tooltip";
import { Alert, AlertDescription } from "@/components/ui/alert";
import { Separator } from "@/components/ui/separator";
import { useRef, useState } from "react";

const Index = () => {
const { violations, isLoading, error, hasValidated, validateData, executeRepair, resolvedViolations, violationTypes, currentDataGraph, currentShapesGraph, resultsTimestamp, logUserAction, isVerifying, fetchSettings, saveSettings, restartServer, clearCache } = usePhoenixApi();
  const violationRefs = useRef<(HTMLDivElement | null)[]>([]);
  const [isSettingsOpen, setIsSettingsOpen] = useState(false);
  const [isRestarting, setIsRestarting] = useState(false);
  const [isClearCacheAlertOpen, setIsClearCacheAlertOpen] = useState(false);

  const handleValidate = async (dataGraph: string, shapesGraph: string) => {
    await validateData(dataGraph, shapesGraph);
  };

  const handleExecuteRepair = async (query: string, focusNode: string) => {
    await executeRepair(query, focusNode);
  };

  const handleRefresh = async () => {
    await validateData(currentDataGraph, currentShapesGraph);
  };

  const handleClearCache = async () => {
    await clearCache();
    // Refresh the data to show the cache is gone
    await handleRefresh();
    setIsClearCacheAlertOpen(false);
  };

  const handleRestart = async () => {
    setIsRestarting(true);
    await restartServer();
    setTimeout(() => {
      window.location.reload();
    }, 7000); // 7 seconds delay
  };

  const handleViolationClick = (index: number) => {
    const element = violationRefs.current[index];
    if (element) {
      element.scrollIntoView({ behavior: 'smooth', block: 'center' });
      element.classList.add('ring-2', 'ring-primary', 'ring-opacity-50');
      setTimeout(() => {
        element.classList.remove('ring-2', 'ring-primary', 'ring-opacity-50');
      }, 2000);
    }
  };

  const sortedViolations = [...violations].sort((a, b) => {
    const aIsResolved = resolvedViolations.has(a.violation_details.focus_node);
    const bIsResolved = resolvedViolations.has(b.violation_details.focus_node);
    if (aIsResolved && !bIsResolved) return -1;
    if (!aIsResolved && bIsResolved) return 1;
    return 0;
  });

  return (
    <div className="min-h-screen bg-background">
      {isRestarting && (
        <div className="fixed inset-0 bg-background/80 backdrop-blur-sm z-50 flex items-center justify-center">
          <div className="flex flex-col items-center gap-4 p-8 bg-background border rounded-lg shadow-xl">
            <Loader2 className="h-8 w-8 animate-spin text-primary" />
            <h2 className="text-xl font-semibold">Backend is Restarting</h2>
            <p className="text-muted-foreground">The application will refresh automatically in a few seconds...</p>
          </div>
        </div>
      )}
      <div className="container mx-auto px-4 py-8 max-w-7xl">
        <PhoenixHeader onSettingsClick={() => setIsSettingsOpen(true)} />

        <SettingsDialog
          isOpen={isSettingsOpen}
          onClose={() => setIsSettingsOpen(false)}
          fetchSettings={fetchSettings}
          onSave={saveSettings}
          restartServer={handleRestart}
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
        <FileUploadSection
          onValidate={handleValidate}
          isValidating={isLoading}
          dataGraphContent={currentDataGraph}
        />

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

              <AlertDialog open={isClearCacheAlertOpen} onOpenChange={setIsClearCacheAlertOpen}>
                <TooltipProvider>
                  <Tooltip>
                    <TooltipTrigger asChild>
                      <Button
                        variant="destructive"
                        onClick={() => setIsClearCacheAlertOpen(true)}
                        disabled={isLoading}
                        className="flex items-center gap-2"
                      >
                        <Trash2 className="h-4 w-4" />
                        Clear Violation KG
                      </Button>
                    </TooltipTrigger>
                    <TooltipContent>
                      <p>Permanently delete the cache of learned violation fixes.</p>
                    </TooltipContent>
                  </Tooltip>
                </TooltipProvider>
                <AlertDialogContent>
                  <AlertDialogHeader>
                    <AlertDialogTitle>Are you absolutely sure?</AlertDialogTitle>
                    <AlertDialogDescription>
                      This action cannot be undone. This will permanently delete the
                      cached Violation Knowledge Graph, including all learned user feedback.
                    </AlertDialogDescription>
                  </AlertDialogHeader>
                  <AlertDialogFooter>
                    <AlertDialogCancel>Cancel</AlertDialogCancel>
                    <AlertDialogAction onClick={handleClearCache}>Continue</AlertDialogAction>
                  </AlertDialogFooter>
                </AlertDialogContent>
              </AlertDialog>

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
                  {sortedViolations.map((violation, index) => (
                    <div
                      key={`${violation.violation_details.focus_node}-${index}`}
                      ref={(el) => (violationRefs.current[index] = el)}
                      className="transition-all duration-300"
                    >
                      <ViolationCard
                        violation={violation}
                        onExecuteRepair={handleExecuteRepair}
                        isResolved={resolvedViolations.has(violation.violation_details.focus_node)}
                        isVerifying={isVerifying === violation.violation_details.focus_node}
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
