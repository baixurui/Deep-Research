"use client";

import { useState } from "react";

import type { ResearchSource, SourceDiscoveryCandidate, SourceDiscoveryRun, SourceDiscoverySuggestion, SourcePolicyRead } from "../lib/types";
import { SourceDiscoveryWorkbench } from "./source-discovery-workbench";
import { SourceIngestionWorkbench } from "./source-ingestion-workbench";

type SourceWorkspaceProps = {
  taskId: string;
  canIngest: boolean;
  initialSources: ResearchSource[];
  policy: SourcePolicyRead;
  initialDiscoveryCandidates: SourceDiscoveryCandidate[];
  initialDiscoveryRuns: SourceDiscoveryRun[];
  discoverySuggestion: SourceDiscoverySuggestion | null;
};

export function SourceWorkspace({
  taskId,
  canIngest,
  initialSources,
  policy,
  initialDiscoveryCandidates,
  initialDiscoveryRuns,
  discoverySuggestion
}: SourceWorkspaceProps) {
  const [sources, setSources] = useState<ResearchSource[]>(initialSources);

  function mergeImportedSources(importedSources: ResearchSource[]) {
    setSources((current) => mergeSources(current, importedSources));
  }

  return (
    <>
      <SourceDiscoveryWorkbench
        taskId={taskId}
        canDiscover={canIngest}
        initialCandidates={initialDiscoveryCandidates}
        initialRuns={initialDiscoveryRuns}
        discoverySuggestion={discoverySuggestion}
        onSourcesImported={mergeImportedSources}
      />
      <SourceIngestionWorkbench taskId={taskId} canIngest={canIngest} initialSources={sources} policy={policy} onSourcesChanged={setSources} />
    </>
  );
}

function mergeSources(current: ResearchSource[], incoming: ResearchSource[]): ResearchSource[] {
  const sourceMap = new Map(current.map((source) => [source.source_id, source]));
  for (const source of incoming) {
    sourceMap.set(source.source_id, source);
  }
  return Array.from(sourceMap.values()).sort((left, right) => Date.parse(right.created_at) - Date.parse(left.created_at));
}
