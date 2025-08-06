import React from "react";
import { Accordion, AccordionContent, AccordionItem, AccordionTrigger } from "@/components/ui/accordion";
import { Table, TableBody, TableCell, TableHead, TableHeader, TableRow } from "@/components/ui/table";
import { Badge } from "@/components/ui/badge";
import { CheckCircle, XCircle, AlertTriangle, ChevronDown } from "lucide-react";
import { Violation } from "@/hooks/usePhoenixApi";

interface ValidationResultsAccordionProps {
  violations: Violation[];
  resolvedViolations: Set<string>;
  violationTypes: { [key: string]: number };
  onViolationClick: (index: number) => void;
}

const getSeverityIcon = (severity: string) => {
  switch (severity?.toLowerCase()) {
    case 'violation':
      return <XCircle className="h-4 w-4 text-destructive" />;
    case 'warning':
      return <AlertTriangle className="h-4 w-4 text-warning" />;
    default:
      return <XCircle className="h-4 w-4 text-destructive" />;
  }
};

const getSeverityBadgeVariant = (severity: string) => {
  switch (severity?.toLowerCase()) {
    case 'violation':
      return 'destructive';
    case 'warning':
      return 'secondary';
    default:
      return 'destructive';
  }
};

export const ValidationResultsAccordion: React.FC<ValidationResultsAccordionProps> = ({
  violations,
  resolvedViolations,
  violationTypes,
  onViolationClick
}) => {
  const resolvedCount = violations.filter(v => resolvedViolations.has(v.violation_details.focus_node)).length;
  const activeCount = violations.length - resolvedCount;

  return (
    <Accordion type="single" collapsible className="w-full">
      <AccordionItem value="validation-results" className="border rounded-lg">
        <AccordionTrigger className="px-4 py-3 hover:no-underline">
          <div className="flex items-center justify-between w-full pr-4">
            <div className="flex items-center gap-3">
              <div className="flex items-center gap-2">
                <CheckCircle className="h-4 w-4 text-success" />
                <span className="font-medium text-success">{resolvedCount} tests passed</span>
              </div>
              <div className="flex items-center gap-2">
                <XCircle className="h-4 w-4 text-destructive" />
                <span className="font-medium text-destructive">{activeCount} tests failed</span>
              </div>
            </div>
          </div>
        </AccordionTrigger>
        <AccordionContent className="px-4 pb-4">
          <Table>
            <TableHeader>
              <TableRow>
                <TableHead className="w-12">Status</TableHead>
                <TableHead>Constraint</TableHead>
                <TableHead>Focus Node</TableHead>
                <TableHead>Severity</TableHead>
                <TableHead>Message</TableHead>
              </TableRow>
            </TableHeader>
            <TableBody>
              {violations.map((violation, index) => {
                const isResolved = resolvedViolations.has(violation.violation_details.focus_node);
                return (
                  <TableRow 
                    key={`${violation.violation_details.focus_node}-${index}`}
                    className="cursor-pointer hover:bg-muted/50"
                    onClick={() => onViolationClick(index)}
                  >
                    <TableCell>
                      {isResolved ? (
                        <CheckCircle className="h-4 w-4 text-success" />
                      ) : (
                        getSeverityIcon(violation.violation_details.severity)
                      )}
                    </TableCell>
                    <TableCell className="font-medium">
                      {violation.violation_details.source_constraint_component}
                    </TableCell>
                    <TableCell className="font-mono text-sm">
                      {violation.violation_details.focus_node}
                    </TableCell>
                    <TableCell>
                      <Badge variant={isResolved ? "secondary" : getSeverityBadgeVariant(violation.violation_details.severity)}>
                        {isResolved ? "Resolved" : violation.violation_details.severity}
                      </Badge>
                    </TableCell>
                    <TableCell className="max-w-xs truncate">
                      {violation.violation_details.result_message}
                    </TableCell>
                  </TableRow>
                );
              })}
            </TableBody>
          </Table>
        </AccordionContent>
      </AccordionItem>
    </Accordion>
  );
};