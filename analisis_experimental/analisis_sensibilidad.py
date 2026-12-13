from pathlib import Path

import pandas as pd
import matplotlib.pyplot as plt


BASE_DIR = Path(__file__).resolve().parent

INPUT_FILE = BASE_DIR / "resultados_sensibilidad.jsonl"

TABLES_DIR = BASE_DIR / "tablas"
FIGURES_DIR = BASE_DIR / "figuras"

TABLES_DIR.mkdir(exist_ok=True)
FIGURES_DIR.mkdir(exist_ok=True)

def load_results():
    df = pd.read_json(INPUT_FILE, lines=True)

    if len(df) != 36:
        raise ValueError("Se esperaban 36 ejecuciones.")

    if df["run_id"].duplicated().any():
        raise ValueError("Existen ejecuciones duplicadas.")

    if not df["status"].eq("OK").all():
        raise ValueError("Existen ejecuciones no exitosas.")

    if not df["feasible"].eq(True).all():
        raise ValueError("Existen soluciones no factibles.")

    if df["objective"].isna().any():
        raise ValueError("Existen valores objetivo ausentes.")

    df["parameter"] = df["params"].apply(
        lambda params: next(iter(params.keys()))
    )

    df["value"] = df["params"].apply(
        lambda params: next(iter(params.values()))
    )

    return df

def calculate_statistics(df):

    summary = (
        df.groupby(
            ["method", "parameter", "value", "instance"]
        )
        .agg(
            repetitions=("objective", "count"),
            mean=("objective", "mean"),
            median=("objective", "median"),
            std=("objective", "std"),
            minimum=("objective", "min"),
            maximum=("objective", "max"),
            mean_time=("elapsed", "mean"),
        )
        .reset_index()
    )

    return summary

def generate_figures(summary):

    settings = {
        "metaheuristic": {
            "title": "Local Search",
            "parameter": "swap_probability",
            "selected": 0.50,
        },
        "vns_tabu": {
            "title": "VNS + Tabu Search",
            "parameter": "cand_size",
            "selected": 200,
        },
    }

    for method, config in settings.items():

        data = summary[summary["method"] == method]

        instances = sorted(data["instance"].unique())

        fig, axes = plt.subplots(
            1, len(instances),
            figsize=(10, 4.5),
            sharey=False,
        )

        for ax, instance in zip(axes, instances):

            subset = (
                data[data["instance"] == instance]
                .sort_values("value")
            )

            x = list(range(len(subset)))

            ax.errorbar(
                x,
                subset["mean"],
                yerr=subset["std"],
                fmt="o-",
                color="#64748b",
                linewidth=1.8,
                markersize=6,
                capsize=5,
            )

            selected = subset[
                subset["value"] == config["selected"]
            ]

            if not selected.empty:

                position = subset["value"].tolist().index(
                    config["selected"]
                )

                ax.scatter(
                    position,
                    selected["mean"].iloc[0],
                    color="#16a34a",
                    s=90,
                    zorder=5,
                    label="Selected configuration",
                )

            ax.set_xticks(x)

            if method == "metaheuristic":
                labels = [
                    f"{v:.2f}" for v in subset["value"]
                ]
            else:
                labels = [
                    f"{v:.0f}" for v in subset["value"]
                ]

            ax.set_xticklabels(labels)

            ax.set_title(
                f"Instance {Path(instance).stem}"
            )

            ax.set_xlabel(config["parameter"])
            ax.set_ylabel("Objective value")

            ax.grid(
                axis="y",
                linestyle="--",
                alpha=0.25,
            )

            ax.spines["top"].set_visible(False)
            ax.spines["right"].set_visible(False)

            ax.legend(frameon=False, fontsize=8)

        fig.suptitle(
            f"Sensitivity analysis - {config['title']}",
            fontsize=14,
            fontweight="bold",
        )

        fig.tight_layout()

        fig.savefig(
            FIGURES_DIR / f"sensibilidad_{method}.png",
            dpi=300,
            bbox_inches="tight",
        )

        fig.savefig(
            FIGURES_DIR / f"sensibilidad_{method}.svg",
            bbox_inches="tight",
        )

        plt.close(fig)

def main():

    df = load_results()

    summary = calculate_statistics(df)

    summary.to_csv(
        TABLES_DIR / "sensibilidad_por_instancia.csv",
        index=False,
        float_format="%.4f",
    )

    generate_figures(summary)

    print("VALIDACION CORRECTA")
    print(f"Ejecuciones: {len(df)}")

    print("\nESTADISTICAS DE SENSIBILIDAD\n")
    print(summary.round(2).to_string(index=False))

    print("\nTablas guardadas en:", TABLES_DIR)
    print("Figuras guardadas en:", FIGURES_DIR)

if __name__ == "__main__":
    main()