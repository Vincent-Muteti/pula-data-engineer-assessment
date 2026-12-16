*# AI Usage Declaration*



*## AI Tool Used*



*\*\*ChatGPT (OpenAI)\*\* was used as an AI assistance tool during the development of this assessment.*



*## Areas Where AI Assistance Was Used*



*AI assistance was used to support:*



*- \*\*Data exploration:\*\* Interpreting exploratory analysis outputs and identifying potential data-quality issues requiring further investigation.*

*- \*\*Database implementation:\*\* Developing and debugging Python and DuckDB code for raw data ingestion, cleaning, dimensional tables, fact-table construction, and yield calculations.*

*- \*\*Data quality:\*\* Designing automated SQL-based validation checks, severity levels, failure counts, and sample-record reporting.*

*- \*\*Geospatial processing:\*\* Supporting district-name standardisation, boundary matching, area calculations, spatial analysis, and map generation.*

*- \*\*Documentation:\*\* Structuring technical notes, the project README, the architecture design, and this declaration.*



*## How AI-Generated Suggestions Were Reviewed*



*AI-generated code and recommendations were treated as assistance rather than accepted without review.*



*I executed the scripts in the project environment, inspected their outputs, and used the resulting counts, schemas, validation results, and generated files to verify the implementation.*



*Where suggestions required changes, I adapted the code to the actual dataset structure and observed execution results. In particular, district-name matching was reviewed using explicit aliases rather than relying entirely on unverified fuzzy matching.*



*Data-quality findings were retained as warnings where the available data did not establish that a record was definitively incorrect. Missing production values were not imputed, and potentially unusual yield values were flagged for investigation rather than silently altered.*



*## Verification and Responsibility*



*I reviewed the implementation and execution results, including:*



*- The number of records loaded into the database and fact table.*

*- The dimension-table counts and state primary-key enforcement.*

*- The results of all nine automated data-quality checks.*

*- The geospatial district matching rate and unmatched-district output.*

*- The generated GeoPackage, map image, and supporting reports.*



*I remain responsible for the submitted code, analytical decisions, assumptions, documentation, and final deliverables. AI assistance did not replace execution and review of the pipeline.*

