"""
Penalty Threshold Determination Test Suite
==========================================

Empirically determines optimal penalty thresholds for QR mask selection using
151 Pokémon URL dataset.

This test analyzes penalty score distributions across all Pokémon to compute
the QRX threshold (mode of avg - stddev), which enables early termination in
ChooseBestMask when a "good enough" mask is found.

Methodology:
1. Generate URLs for all 151 Pokémon using pattern:
   - V3:  'HTTPS://GBQR.US/' + pokemon_name × 3
   - V5:  'HTTPS://GBQR.US/' + pokemon_name × 5
   - V11: 'HTTPS://GBQR.US/' + pokemon_name × 11

2. For each URL:
   - Generate QR code
   - Test all 8 mask patterns
   - Compute penalty for each mask
   - Calculate statistics: min, max, avg, stddev
   - Compute QRX = avg - stddev

3. Determine threshold:
   - Mode(QRX) across all 151 Pokémon
   - This represents the most common "1 stddev below average" penalty score

4. The threshold enables early termination: accept first mask with penalty ≤ threshold

Usage:
    pytest tests/qr/test_penalty_thresholds.py -v -s
"""

import pytest
import statistics
from typing import Dict, List, Tuple
from collections import Counter

from tests.qr.test_matrix import QRMatrixGenerator
from tools.qr_version_metadata import get_version

# 151 Original Pokémon (Generation 1)
POKEMON_NAMES = [
    "BULBASAUR", "IVYSAUR", "VENUSAUR", "CHARMANDER", "CHARMELEON", "CHARIZARD",
    "SQUIRTLE", "WARTORTLE", "BLASTOISE", "CATERPIE", "METAPOD", "BUTTERFREE",
    "WEEDLE", "KAKUNA", "BEEDRILL", "PIDGEY", "PIDGEOTTO", "PIDGEOT",
    "RATTATA", "RATICATE", "SPEAROW", "FEAROW", "EKANS", "ARBOK",
    "PIKACHU", "RAICHU", "SANDSHREW", "SANDSLASH", "NIDORANF", "NIDORINA",
    "NIDOQUEEN", "NIDORANM", "NIDORINO", "NIDOKING", "CLEFAIRY", "CLEFABLE",
    "VULPIX", "NINETALES", "JIGGLYPUFF", "WIGGLYTUFF", "ZUBAT", "GOLBAT",
    "ODDISH", "GLOOM", "VILEPLUME", "PARAS", "PARASECT", "VENONAT",
    "VENOMOTH", "DIGLETT", "DUGTRIO", "MEOWTH", "PERSIAN", "PSYDUCK",
    "GOLDUCK", "MANKEY", "PRIMEAPE", "GROWLITHE", "ARCANINE", "POLIWAG",
    "POLIWHIRL", "POLIWRATH", "ABRA", "KADABRA", "ALAKAZAM", "MACHOP",
    "MACHOKE", "MACHAMP", "BELLSPROUT", "WEEPINBELL", "VICTREEBEL", "TENTACOOL",
    "TENTACRUEL", "GEODUDE", "GRAVELER", "GOLEM", "PONYTA", "RAPIDASH",
    "SLOWPOKE", "SLOWBRO", "MAGNEMITE", "MAGNETON", "FARFETCHD", "DODUO",
    "DODRIO", "SEEL", "DEWGONG", "GRIMER", "MUK", "SHELLDER",
    "CLOYSTER", "GASTLY", "HAUNTER", "GENGAR", "ONIX", "DROWZEE",
    "HYPNO", "KRABBY", "KINGLER", "VOLTORB", "ELECTRODE", "EXEGGCUTE",
    "EXEGGUTOR", "CUBONE", "MAROWAK", "HITMONLEE", "HITMONCHAN", "LICKITUNG",
    "KOFFING", "WEEZING", "RHYHORN", "RHYDON", "CHANSEY", "TANGELA",
    "KANGASKHAN", "HORSEA", "SEADRA", "GOLDEEN", "SEAKING", "STARYU",
    "STARMIE", "MRMIME", "SCYTHER", "JYNX", "ELECTABUZZ", "MAGMAR",
    "PINSIR", "TAUROS", "MAGIKARP", "GYARADOS", "LAPRAS", "DITTO",
    "EEVEE", "VAPOREON", "JOLTEON", "FLAREON", "PORYGON", "OMANYTE",
    "OMASTAR", "KABUTO", "KABUTOPS", "AERODACTYL", "SNORLAX", "ARTICUNO",
    "ZAPDOS", "MOLTRES", "DRATINI", "DRAGONAIR", "DRAGONITE", "MEWTWO",
    "MEW"
]


class ThresholdAnalyzer:
    """Analyzes penalty distributions to determine optimal thresholds."""

    def __init__(self, version_id: int):
        """
        Initialize analyzer for specific QR version.

        Args:
            version_id: QR version (3, 5, or 11)
        """
        self.version_id = version_id
        self.meta = get_version(version_id)
        self.gen = QRMatrixGenerator(self.meta)
        self.size = self.gen.size

        # Version-specific URL pattern (repetition count)
        self.repetitions = {3: 3, 5: 5, 11: 11}[version_id]

    def generate_url(self, pokemon_name: str) -> str:
        """
        Generate version-appropriate URL for Pokémon.

        Args:
            pokemon_name: Pokémon name in UPPERCASE

        Returns:
            URL string ready for QR encoding
        """
        base = 'HTTPS://GBQR.US/ABCDEF/'
        repeated = pokemon_name * self.repetitions
        url = base + repeated

        # Truncate to max chars if needed
        max_chars = self.meta.max_chars
        if len(url) > max_chars:
            url = url[:max_chars]

        return url

    def analyze_url(self, url: str, pokemon_name: str = "") -> Dict:
        """
        Generate QR code with all 8 masks and compute penalty statistics.

        Args:
            url: URL to encode
            pokemon_name: Optional Pokémon name for logging

        Returns:
            Dictionary with penalty statistics:
            {
                'pokemon': str,
                'url': str,
                'penalties': List[int],  # 8 penalty scores (one per mask)
                'best_mask': int,         # Mask with lowest penalty
                'worst_mask': int,        # Mask with highest penalty
                'avg': float,             # Average penalty
                'stddev': float,          # Standard deviation
                'qrx': float,             # avg - stddev (threshold candidate)
                'min': int,               # Minimum penalty
                'max': int,               # Maximum penalty
                'range': int,             # max - min
            }
        """
        # Import encoding and ECC dependencies
        from tests.qr.test_alphanumeric import AlphanumericEncoder
        from tests.qr.test_ecc import QRReedSolomon

        # Encode URL to get codewords
        encoder = AlphanumericEncoder()
        rs = QRReedSolomon(version_id=self.version_id)

        data = encoder.encode(url)
        ecc = rs.generate_ecc(data)
        codewords = data + ecc

        # Initialize matrix (before masking)
        self.gen.matrix = [[0 for _ in range(self.size)] for _ in range(self.size)]
        self.gen._place_finder_patterns()
        self.gen._place_separators()
        self.gen._place_timing_patterns()
        self.gen._place_alignment_patterns()
        self.gen._reserve_format_areas()
        self.gen._place_data_modules(codewords)

        # Save base matrix (unmasked)
        import copy
        base_matrix = copy.deepcopy(self.gen.matrix)

        penalties = []

        # Test all 8 masks
        for mask_idx in range(8):
            # Restore unmasked matrix
            self.gen.matrix = copy.deepcopy(base_matrix)

            # Apply this specific mask
            self.gen._apply_mask(mask_idx)

            # Calculate penalty
            penalty = self.gen._calculate_penalty(self.gen.matrix)
            penalties.append(penalty)

        # Compute statistics
        avg = statistics.mean(penalties)
        stddev = statistics.stdev(penalties) if len(penalties) > 1 else 0
        qrx = avg - stddev

        return {
            'pokemon': pokemon_name,
            'url': url,
            'penalties': penalties,
            'best_mask': penalties.index(min(penalties)),
            'worst_mask': penalties.index(max(penalties)),
            'avg': avg,
            'stddev': stddev,
            'qrx': qrx,
            'min': min(penalties),
            'max': max(penalties),
            'range': max(penalties) - min(penalties),
        }

    def analyze_all_pokemon(self) -> List[Dict]:
        """
        Analyze all 151 Pokémon URLs.

        Returns:
            List of result dictionaries (one per Pokémon)
        """
        results = []
        for name in POKEMON_NAMES:
            url = self.generate_url(name)
            result = self.analyze_url(url, pokemon_name=name)
            results.append(result)
        return results

    def compute_global_threshold(self, results: List[Dict]) -> Dict:
        """
        Compute global threshold from all Pokémon results.

        Args:
            results: List of per-Pokémon analysis results

        Returns:
            Dictionary with threshold statistics:
            {
                'qrx_values': List[float],   # All QRX values
                'qrx_mode': float,            # Mode (most common) QRX
                'qrx_median': float,          # Median QRX
                'qrx_mean': float,            # Mean QRX
                'recommended_threshold': int, # Mode (rounded)
                'distribution': Counter,      # QRX distribution histogram
            }
        """
        qrx_values = [r['qrx'] for r in results]

        # Round to integers for mode calculation
        qrx_integers = [int(round(qrx)) for qrx in qrx_values]
        qrx_mode = statistics.mode(qrx_integers)
        qrx_median = statistics.median(qrx_values)
        qrx_mean = statistics.mean(qrx_values)

        # Recommended threshold: mode (most common value)
        recommended = qrx_mode

        return {
            'qrx_values': qrx_values,
            'qrx_mode': qrx_mode,
            'qrx_median': qrx_median,
            'qrx_mean': qrx_mean,
            'recommended_threshold': recommended,
            'distribution': Counter(qrx_integers),
        }


@pytest.mark.parametrize("version_id", [3])  # Start with V3 only
def test_threshold_determination(version_id):
    """
    Determine optimal penalty threshold for QR version.

    This test generates QR codes for all 151 Pokémon, computes penalty
    distributions, and outputs recommended thresholds for ASM implementation.
    """
    analyzer = ThresholdAnalyzer(version_id)

    print(f"\n{'='*70}")
    print(f"QR Version {version_id} Threshold Analysis")
    print(f"{'='*70}")

    # Analyze all Pokémon (this may take 10-30 seconds)
    print(f"\nAnalyzing 151 Pokémon URLs...")
    results = analyzer.analyze_all_pokemon()

    # Compute global statistics
    global_stats = analyzer.compute_global_threshold(results)

    # Print summary
    print(f"\n{'='*70}")
    print(f"RESULTS")
    print(f"{'='*70}")
    print(f"Sample Size: {len(results)} Pokémon")
    print(f"QRX Mode:    {global_stats['qrx_mode']}")
    print(f"QRX Median:  {global_stats['qrx_median']:.2f}")
    print(f"QRX Mean:    {global_stats['qrx_mean']:.2f}")
    print(f"\nRecommended Threshold: {global_stats['recommended_threshold']}")

    # Print distribution histogram
    print(f"\nQRX Distribution (rounded to integers):")
    print(f"{'Value':>6} | {'Count':>5} | Histogram")
    print(f"{'-'*6}-+-{'-'*5}-+-{'-'*40}")
    for qrx, count in sorted(global_stats['distribution'].items()):
        bar = '█' * (count // 2)  # Scale by 2 for readability
        is_mode = '← MODE' if qrx == global_stats['qrx_mode'] else ''
        print(f"{qrx:>6} | {count:>5} | {bar} {is_mode}")

    # Print top 5 and bottom 5 Pokémon by QRX
    print(f"\nTop 5 Pokémon (lowest QRX - easiest to satisfy):")
    print(f"{'Rank':>4} | {'Pokémon':<12} | QRX    | Min    | Max    | Range")
    print(f"{'-'*4}-+-{'-'*12}-+-{'-'*6}-+-{'-'*6}-+-{'-'*6}-+-{'-'*6}")
    sorted_results = sorted(results, key=lambda r: r['qrx'])
    for i, r in enumerate(sorted_results[:5], 1):
        print(f"{i:>4} | {r['pokemon']:<12} | {r['qrx']:6.1f} | {r['min']:6d} | {r['max']:6d} | {r['range']:6d}")

    print(f"\nBottom 5 Pokémon (highest QRX - hardest to satisfy):")
    print(f"{'Rank':>4} | {'Pokémon':<12} | QRX    | Min    | Max    | Range")
    print(f"{'-'*4}-+-{'-'*12}-+-{'-'*6}-+-{'-'*6}-+-{'-'*6}-+-{'-'*6}")
    for i, r in enumerate(sorted_results[-5:], 147):
        print(f"{i:>4} | {r['pokemon']:<12} | {r['qrx']:6.1f} | {r['min']:6d} | {r['max']:6d} | {r['range']:6d}")

    # Validation: threshold should be reasonable
    assert 0 < global_stats['recommended_threshold'] < 10000, \
        f"Threshold {global_stats['recommended_threshold']} seems unreasonable"

    # Print ASM constant (for copy-paste into code)
    print(f"\n{'='*70}")
    print(f"ASM CONSTANT (for data/qr/qr_penalty_thresholds.asm)")
    print(f"{'='*70}")
    print(f"DEF QR_V{version_id}_PENALTY_THRESHOLD EQU {global_stats['recommended_threshold']}")
    print(f"{'='*70}\n")

    return global_stats


def test_threshold_analysis_v3():
    """Convenience wrapper for V3 analysis."""
    return test_threshold_determination(3)


@pytest.mark.skip(reason="V5 not yet implemented")
def test_threshold_analysis_v5():
    """Convenience wrapper for V5 analysis."""
    return test_threshold_determination(5)


@pytest.mark.skip(reason="V11 not yet implemented")
def test_threshold_analysis_v11():
    """Convenience wrapper for V11 analysis."""
    return test_threshold_determination(11)


def test_sample_pokemon_analysis():
    """
    Quick test with just 5 Pokémon to verify analysis infrastructure.

    This test runs much faster and is useful for development/debugging.
    """
    analyzer = ThresholdAnalyzer(version_id=3)

    print(f"\n{'='*70}")
    print(f"Sample Analysis: 5 Pokémon")
    print(f"{'='*70}")

    # Test with first 5 Pokémon
    sample_names = POKEMON_NAMES[:5]
    results = []

    for name in sample_names:
        url = analyzer.generate_url(name)
        result = analyzer.analyze_url(url, pokemon_name=name)
        results.append(result)

        print(f"\n{name}:")
        print(f"  URL:       {url}")
        print(f"  Penalties: {result['penalties']}")
        print(f"  Best mask: {result['best_mask']} (penalty={result['min']})")
        print(f"  Avg:       {result['avg']:.1f}")
        print(f"  Stddev:    {result['stddev']:.1f}")
        print(f"  QRX:       {result['qrx']:.1f}")

    # All results should have 8 penalties
    for r in results:
        assert len(r['penalties']) == 8, \
            f"{r['pokemon']}: Expected 8 penalties, got {len(r['penalties'])}"

    # QRX should be reasonable (positive, less than max penalty)
    for r in results:
        assert 0 < r['qrx'] < r['max'], \
            f"{r['pokemon']}: QRX {r['qrx']} out of reasonable range [0, {r['max']}]"

    print(f"\n{'='*70}")
    print("Sample analysis passed!")
    print(f"{'='*70}\n")


if __name__ == "__main__":
    # Run V3 analysis
    test_threshold_determination(3)
