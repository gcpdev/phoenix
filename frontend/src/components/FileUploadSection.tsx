import { useState, useEffect } from "react";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Button } from "@/components/ui/button";
import { Textarea } from "@/components/ui/textarea";
import { Label } from "@/components/ui/label";
import { Upload, FileText, Database, Loader2 } from "lucide-react";
import { useToast } from "@/hooks/use-toast";

interface FileUploadSectionProps {
  onValidate: (dataGraph: string, shapesGraph: string) => Promise<void>;
  isValidating: boolean;
  dataGraphContent: string;
}

export function FileUploadSection({ onValidate, isValidating, dataGraphContent }: FileUploadSectionProps) {
  const [dataGraph, setDataGraph] = useState(dataGraphContent);
  const [shapesGraph, setShapesGraph] = useState("");
  const { toast } = useToast();

  useEffect(() => {
    setDataGraph(dataGraphContent);
  }, [dataGraphContent]);

  const handleFileUpload = (
    event: React.ChangeEvent<HTMLInputElement>,
    setContent: (content: string) => void
  ) => {
    const file = event.target.files?.[0];
    if (!file) return;

    const reader = new FileReader();
    reader.onload = (e) => {
      const content = e.target?.result as string;
      setContent(content);
      toast({
        title: "File Loaded",
        description: `${file.name} has been loaded successfully.`,
      });
    };
    reader.readAsText(file);
  };

  const handleValidate = async () => {
    if (!dataGraph.trim() && !shapesGraph.trim()) {
      toast({
        title: "No Data Provided",
        description: "Please provide at least one graph or use sample data by clicking Validate.",
        variant: "destructive",
      });
      return;
    }

    await onValidate(dataGraph, shapesGraph);
  };

  const loadSampleData = () => {
    const sampleDataGraph = `@prefix ex: <http://example.org/ns#> .
@prefix foaf: <http://xmlns.com/foaf/0.1/> .
@prefix xsd: <http://www.w3.org/2001/XMLSchema#> .

ex:person123 a foaf:Person .
ex:person456 a foaf:Person ;
    foaf:name "John Doe", "Janet Doe" .
ex:person789 a foaf:Person ;
    foaf:name "Alice Smith" ;
    foaf:age "twenty-five" .`;

    const sampleShapesGraph = `@prefix sh: <http://www.w3.org/ns/shacl#> .
@prefix foaf: <http://xmlns.com/foaf/0.1/> .
@prefix xsd: <http://www.w3.org/2001/XMLSchema#> .

[] a sh:NodeShape ;
    sh:targetClass foaf:Person ;
    sh:property [
        sh:path foaf:name ;
        sh:minCount 1 ;
        sh:maxCount 1 ;
        sh:datatype xsd:string ;
    ] ;
    sh:property [
        sh:path foaf:age ;
        sh:datatype xsd:integer ;
    ] .`;

    setDataGraph(sampleDataGraph);
    setShapesGraph(sampleShapesGraph);
    
    toast({
      title: "Sample Data Loaded",
      description: "Sample RDF data and SHACL shapes have been loaded for demonstration.",
    });
  };

  return (
    <div className="space-y-6">
      <Card>
        <CardHeader>
          <CardTitle className="flex items-center gap-2">
            <Upload className="h-5 w-5" />
            Data Upload & Configuration
          </CardTitle>
        </CardHeader>
        <CardContent className="space-y-6">
          <div className="grid md:grid-cols-2 gap-6">
            {/* Data Graph Upload */}
            <div className="space-y-3">
              <Label htmlFor="data-graph" className="text-base font-semibold flex items-center gap-2">
                <Database className="h-4 w-4" />
                RDF Data Graph
              </Label>
              <div className="space-y-2">
                <input
                  type="file"
                  accept=".ttl,.rdf,.n3,.nt"
                  onChange={(e) => handleFileUpload(e, setDataGraph)}
                  className="block w-full text-sm text-muted-foreground file:mr-4 file:py-2 file:px-4 file:rounded-md file:border-0 file:text-sm file:font-medium file:bg-primary file:text-primary-foreground hover:file:bg-primary/80"
                />
                <Textarea
                  id="data-graph"
                  placeholder="Paste your RDF data here (Turtle format) or upload a file above..."
                  value={dataGraph}
                  onChange={(e) => setDataGraph(e.target.value)}
                  className="min-h-[300px] font-mono text-xs"
                />
              </div>
            </div>

            {/* SHACL Shapes Upload */}
            <div className="space-y-3">
              <Label htmlFor="shapes-graph" className="text-base font-semibold flex items-center gap-2">
                <FileText className="h-4 w-4" />
                SHACL Shapes Graph
              </Label>
              <div className="space-y-2">
                <input
                  type="file"
                  accept=".ttl,.rdf,.n3,.nt"
                  onChange={(e) => handleFileUpload(e, setShapesGraph)}
                  className="block w-full text-sm text-muted-foreground file:mr-4 file:py-2 file:px-4 file:rounded-md file:border-0 file:text-sm file:font-medium file:bg-primary file:text-primary-foreground hover:file:bg-primary/80"
                />
                <Textarea
                  id="shapes-graph"
                  placeholder="Paste your SHACL shapes here (Turtle format) or upload a file above..."
                  value={shapesGraph}
                  onChange={(e) => setShapesGraph(e.target.value)}
                  className="min-h-[300px] font-mono text-xs"
                />
              </div>
            </div>
          </div>

          <div className="flex flex-col sm:flex-row gap-3 pt-4 border-t">
            <Button
              onClick={loadSampleData}
              variant="outline"
              disabled={isValidating}
              className="flex items-center gap-2"
            >
              <FileText className="h-4 w-4" />
              Load Sample Data
            </Button>
            
            <Button
              onClick={handleValidate}
              disabled={isValidating || (!dataGraph.trim() && !shapesGraph.trim())}
              className="flex items-center gap-2 bg-gradient-to-r from-primary to-accent hover:opacity-90 disabled:opacity-50"
            >
              <Database className="h-4 w-4" />
              {isValidating ? (
                <>
                  <Loader2 className="mr-2 h-4 w-4 animate-spin" />
                  Validating...
                </>
              ) : (
                "Validate Data Quality"
              )}
            </Button>
          </div>
        </CardContent>
      </Card>
    </div>
  );
}