"""
Lyra Intelligence Engine - Core orchestration module

A scalable intelligence infrastructure for analyzing massive codebases.
Designed for cloud-scale processing with enterprise-grade scalability.
"""

import asyncio
import logging
import time
from dataclasses import dataclass, field
from typing import Dict, List, Optional, Any
from enum import Enum
from pathlib import Path
import json

from ..analyzers.ast_analyzer import ASTAnalyzer, ASTAnalyzerConfig
from ..analyzers.dependency_mapper import DependencyMapper, DependencyMapperConfig
from ..analyzers.pattern_detector import PatternDetector, PatternDetectorConfig
from ..collectors.file_crawler import CrawlerConfig, FileCrawler
from ..collectors.git_collector import GitCollector, GitCollectorConfig

logger = logging.getLogger(__name__)

DOC_EXTENSIONS = {".md", ".rst", ".txt", ".adoc"}


class AnalysisScope(Enum):
    """Defines the scope of analysis operations."""
    FILE = "file"
    DIRECTORY = "directory"
    REPOSITORY = "repository"
    MULTI_REPO = "multi_repo"
    ORGANIZATION = "organization"


class ProcessingMode(Enum):
    """Processing modes for different resource scenarios."""
    LOCAL = "local"           # Single machine, limited resources
    DISTRIBUTED = "distributed"  # Multiple workers, moderate scale
    CLOUD_MASSIVE = "cloud_massive"  # Full cloud scale, parallel everything


@dataclass
class EngineConfig:
    """Configuration for the intelligence engine."""
    name: str = "lyra-intel"
    version: str = "0.1.0"
    
    # Target configuration
    target_repos: List[str] = field(default_factory=list)
    output_dir: Path = field(default_factory=lambda: Path("./output"))
    
    # Processing configuration
    mode: ProcessingMode = ProcessingMode.LOCAL
    max_workers: int = 8
    batch_size: int = 1000
    
    # Cloud configuration (for massive scale)
    cloud_provider: Optional[str] = None  # "aws", "gcp", "azure"
    cloud_region: Optional[str] = None
    max_cloud_workers: int = 1000
    cloud_budget_limit: float = 0.0  # Optional budget limit
    
    # Analysis options
    enable_ast_analysis: bool = True
    enable_dependency_graph: bool = True
    enable_git_history: bool = True
    enable_doc_mapping: bool = True
    enable_pattern_detection: bool = True
    
    # Storage configuration
    db_backend: str = "sqlite"  # "sqlite", "postgres", "bigquery"
    db_connection_string: Optional[str] = None
    
    def to_dict(self) -> Dict[str, Any]:
        """Convert config to dictionary."""
        return {
            "name": self.name,
            "version": self.version,
            "target_repos": self.target_repos,
            "output_dir": str(self.output_dir),
            "mode": self.mode.value,
            "max_workers": self.max_workers,
            "batch_size": self.batch_size,
            "cloud_provider": self.cloud_provider,
            "cloud_region": self.cloud_region,
            "max_cloud_workers": self.max_cloud_workers,
            "cloud_budget_limit": self.cloud_budget_limit,
            "enable_ast_analysis": self.enable_ast_analysis,
            "enable_dependency_graph": self.enable_dependency_graph,
            "enable_git_history": self.enable_git_history,
            "enable_doc_mapping": self.enable_doc_mapping,
            "enable_pattern_detection": self.enable_pattern_detection,
            "db_backend": self.db_backend,
            "db_connection_string": self.db_connection_string,
        }


@dataclass
class AnalysisResult:
    """Result from an analysis operation."""
    success: bool
    scope: AnalysisScope
    target: str
    metrics: Dict[str, Any] = field(default_factory=dict)
    artifacts: List[str] = field(default_factory=list)
    errors: List[str] = field(default_factory=list)
    duration_seconds: float = 0.0


class LyraIntelEngine:
    """
    Main intelligence engine orchestrator.
    
    Coordinates all analysis components:
    - File collectors (crawl repositories)
    - Code analyzers (AST, patterns, complexity)
    - Dependency mappers (imports, relationships)
    - Git historians (commit analysis, blame)
    - Doc parsers (documentation extraction)
    - Agent fleet (parallel AI analysis)
    - Storage layer (persist results)
    - Visualizers (graphs, reports)
    """
    
    def __init__(self, config: Optional[EngineConfig] = None):
        self.config = config or EngineConfig()
        self._collectors = {}
        self._analyzers = {}
        self._agents = []
        self._storage = None
        self._initialized = False
        
    async def initialize(self) -> None:
        """Initialize all engine components."""
        logger.info(f"Initializing Lyra Intel Engine v{self.config.version}")
        logger.info(f"Mode: {self.config.mode.value}")
        
        # Initialize storage
        await self._init_storage()
        
        # Initialize collectors
        await self._init_collectors()
        
        # Initialize analyzers
        await self._init_analyzers()
        
        # Initialize agent fleet (for cloud_massive mode)
        if self.config.mode == ProcessingMode.CLOUD_MASSIVE:
            await self._init_agent_fleet()
            
        self._initialized = True
        logger.info("Engine initialization complete")
        
    async def _init_storage(self) -> None:
        """Initialize storage backend."""
        logger.info(f"Initializing storage: {self.config.db_backend}")
        # Storage initialization will be implemented in storage module
        
    async def _init_collectors(self) -> None:
        """Initialize data collectors."""
        logger.info("Initializing collectors...")
        # Collectors will be registered from collectors module
        
    async def _init_analyzers(self) -> None:
        """Initialize code analyzers."""
        logger.info("Initializing analyzers...")
        # Analyzers will be registered from analyzers module
        
    async def _init_agent_fleet(self) -> None:
        """Initialize parallel AI agent fleet for massive scale."""
        logger.info(f"Initializing agent fleet: {self.config.max_cloud_workers} workers")
        # Agent fleet will be initialized for cloud-scale processing
        
    async def analyze_repository(self, repo_path: str) -> AnalysisResult:
        """
        Perform comprehensive analysis of a repository.
        
        Args:
            repo_path: Path to the repository to analyze
            
        Returns:
            AnalysisResult with all findings
        """
        if not self._initialized:
            await self.initialize()
            
        logger.info(f"Starting analysis of: {repo_path}")
        
        result = AnalysisResult(
            success=True,
            scope=AnalysisScope.REPOSITORY,
            target=repo_path,
        )
        started = time.monotonic()

        try:
            # Phase 1: File collection
            files = await self._collect_files(repo_path)
            result.metrics["total_files"] = len(files)
            result.metrics["total_lines"] = sum(f.get("line_count") or 0 for f in files)

            # Phase 2: Code analysis
            ast_results: Dict[str, Any] = {"results": [], "total_nodes": 0}
            if self.config.enable_ast_analysis or self.config.enable_dependency_graph \
                    or self.config.enable_pattern_detection:
                ast_results = await self._analyze_ast(files)
            if self.config.enable_ast_analysis:
                result.metrics["ast_nodes"] = ast_results.get("total_nodes", 0)

            # Phase 3: Dependency mapping
            if self.config.enable_dependency_graph:
                deps = await self._map_dependencies(ast_results.get("results", []), repo_path)
                result.metrics["dependencies"] = len(deps)

            # Phase 4: Git history
            if self.config.enable_git_history:
                history = await self._analyze_git_history(repo_path)
                result.metrics["commits"] = history.get("total_commits", 0)

            # Phase 5: Documentation mapping
            if self.config.enable_doc_mapping:
                docs = await self._map_documentation(files)
                result.metrics["doc_files"] = len(docs)

            # Phase 6: Pattern detection
            if self.config.enable_pattern_detection:
                patterns = await self._detect_patterns(files, ast_results.get("results", []))
                result.metrics["patterns_found"] = len(patterns)

        except Exception as e:
            logger.error(f"Analysis failed: {e}")
            result.success = False
            result.errors.append(str(e))

        result.duration_seconds = time.monotonic() - started
        return result
    
    async def _collect_files(self, repo_path: str) -> List[Dict[str, Any]]:
        """Collect all files from the repository."""
        if not Path(repo_path).is_dir():
            raise FileNotFoundError(f"Repository path is not a directory: {repo_path}")
        crawler = FileCrawler(CrawlerConfig(max_workers=self.config.max_workers))
        files = await crawler.collect_all(repo_path)
        return [f.to_dict() for f in files]

    async def _analyze_ast(self, files: List[Dict[str, Any]]) -> Dict[str, Any]:
        """Analyze the AST of every source file in a supported language."""
        analyzer = ASTAnalyzer(ASTAnalyzerConfig(max_workers=self.config.max_workers))
        source_paths = [
            f["path"] for f in files
            if not f.get("is_binary") and analyzer.get_language(f["path"])
        ]
        analyzed = await analyzer.analyze_files(source_paths)
        results = [r for r in analyzed if "error" not in r]
        failures = [r["error"] for r in analyzed if "error" in r]
        for failure in failures:
            logger.debug(f"AST analysis skipped a file: {failure}")
        summary = analyzer.get_summary(results)
        return {
            "results": results,
            "failed_files": len(failures),
            "total_nodes": summary["total_code_units"],
            "summary": summary,
        }

    async def _map_dependencies(
        self, ast_results: List[Dict[str, Any]], repo_path: str
    ) -> List[Dict[str, Any]]:
        """Map import dependencies between files."""
        mapper = DependencyMapper(DependencyMapperConfig(max_workers=self.config.max_workers))
        graph = await mapper.map_dependencies(ast_results, repo_path)
        return [edge.to_dict() for edge in graph.edges]

    async def _analyze_git_history(self, repo_path: str) -> Dict[str, Any]:
        """Analyze git commit history. A directory outside any git repository has none."""
        resolved = Path(repo_path).resolve()
        if not any((p / ".git").exists() for p in [resolved, *resolved.parents]):
            return {"total_commits": 0}
        collector = GitCollector(GitCollectorConfig(
            max_workers=self.config.max_workers,
            include_file_changes=False,
            include_diff_stats=False,
        ))
        commits = await collector.get_all_commits(str(resolved))
        stats = await collector.get_stats(commits)
        stats["total_commits"] = len(commits)
        return stats

    async def _map_documentation(self, files: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
        """Map documentation files to the source files they reference by path."""
        analyzer = ASTAnalyzer()
        source_paths = [
            f["relative_path"] for f in files
            if not f.get("is_binary") and analyzer.get_language(f["path"])
        ]
        docs = []
        for f in files:
            if f.get("is_binary") or f.get("extension", "").lower() not in DOC_EXTENSIONS:
                continue
            try:
                text = Path(f["path"]).read_text(encoding="utf-8", errors="ignore")
            except OSError as e:
                logger.warning(f"Could not read documentation file {f['path']}: {e}")
                continue
            docs.append({
                "path": f["relative_path"],
                "references": [p for p in source_paths if p in text],
            })
        return docs

    async def _detect_patterns(
        self, files: List[Dict[str, Any]], ast_results: List[Dict[str, Any]]
    ) -> List[Dict[str, Any]]:
        """Detect code patterns and anti-patterns in source files."""
        analyzer = ASTAnalyzer()
        detector = PatternDetector(PatternDetectorConfig(max_workers=self.config.max_workers))
        source_paths = [
            f["path"] for f in files
            if not f.get("is_binary") and analyzer.get_language(f["path"])
        ]
        ast_by_path = {r.get("file_path"): r for r in ast_results}
        matches_by_file = await detector.detect_in_files(source_paths, ast_by_path)
        return [
            match.to_dict()
            for matches in matches_by_file.values()
            for match in matches
        ]

    async def analyze_multi_repo(self, repos: List[str]) -> List[AnalysisResult]:
        """
        Analyze multiple repositories in parallel.
        
        For cloud_massive mode, this distributes work across
        the entire agent fleet.
        """
        if self.config.mode == ProcessingMode.CLOUD_MASSIVE:
            return await self._cloud_parallel_analyze(repos)
        else:
            tasks = [self.analyze_repository(repo) for repo in repos]
            return await asyncio.gather(*tasks)
    
    async def _cloud_parallel_analyze(self, repos: List[str]) -> List[AnalysisResult]:
        """Analyze repositories with bounded concurrency.

        Remote dispatch needs a deployed worker cluster, so every repository is
        analyzed by this process, at most ``max_workers`` at a time, and each
        gets a result.
        """
        logger.info(
            f"Analyzing {len(repos)} repos with {self.config.max_workers} concurrent workers"
        )
        semaphore = asyncio.Semaphore(self.config.max_workers)

        async def bounded(repo: str) -> AnalysisResult:
            async with semaphore:
                return await self.analyze_repository(repo)

        return list(await asyncio.gather(*(bounded(repo) for repo in repos)))
    
    def generate_report(self, results: List[AnalysisResult]) -> str:
        """Generate comprehensive analysis report."""
        report = {
            "engine": self.config.name,
            "version": self.config.version,
            "mode": self.config.mode.value,
            "results": [
                {
                    "target": r.target,
                    "success": r.success,
                    "metrics": r.metrics,
                    "errors": r.errors,
                }
                for r in results
            ],
        }
        return json.dumps(report, indent=2)


# Convenience function for quick analysis
async def analyze(repo_path: str, mode: ProcessingMode = ProcessingMode.LOCAL) -> AnalysisResult:
    """Quick analysis of a single repository."""
    config = EngineConfig(mode=mode)
    engine = LyraIntelEngine(config)
    return await engine.analyze_repository(repo_path)
