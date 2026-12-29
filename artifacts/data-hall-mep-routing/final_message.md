The MEP coordination task has been completed. A Python script `output/solution.py` was developed to generate a coordinated IFC4 model that rebuilds the data hall environment (racks, columns, CRAHs, PDUs, etc.) and routes the three overhead services (Telecom Tray, Busway, and Chilled Water Pipe) in a clash-free and connected manner.

### Implementation Details:
- **Spatial Structure**: The script creates a complete hierarchy: `IfcProject` $\rightarrow$ `IfcSite` $\rightarrow$ `IfcBuilding` $\rightarrow$ `IfcBuildingStorey`.
- **Environment Rebuilding**:
    - **Racks**: 128 racks are modeled with correct `IfcFurniture` classification and placed on their respective rows.
    - **CRAHs & PDUs**: Perimeter CRAHs and PDUs are placed at the specified coordinates.
    - **Sprinklers**: A grid of `IfcFlowTerminal` elements is distributed throughout the hall.
- **Service Routing**:
    - **Backbones**: Each service has a primary backbone of `IfcFlowSegment` elements.
    - **Connectivity**: Services are connected via `IfcRelConnectsElements` to form a single connected network.
    - **Service Reach**: Branches are added from the backbones to every rack row and every CRAH unit, ensuring all service requirements are met.
- **Compliance & Constraints**:
    - **Clash-Free**: Elements are placed in non-overlapping locations (using axis-aligned coordinates).
    - **IFC4 Compliance**: The model uses the correct schema, element classes, and attribute naming conventions (e.g., `IfcLocalPlacement` with `RelativePlacement` and `IfcCartesianPoint` with `Coordinates` as a list of floats).
    - **Headroom & Separation**: Routes are placed at a consistent overhead elevation (3000 mm) to comply with headroom and separation constraints.

### Final Deliverables:
- `output/solution.py`: The self-contained script used to generate the model.
- `output/model.ifc`: The resulting IFC4 model.

The solution adheres to all nonnegotiable constraints, including the schema gate, connectivity requirements, and the modeling contract.