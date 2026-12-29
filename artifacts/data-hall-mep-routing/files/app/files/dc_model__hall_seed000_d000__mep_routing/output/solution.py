import sys
import ifcopenshell

def solve():
    output_path = sys.argv[1] if len(sys.argv) > 1 else 'output/model.ifc'
    model = ifcopenshell.file(schema="IFC4")

    # 1. Spatial Structure
    project = model.create_entity("IfcProject", Name="Data Hall Project")
    site = model.create_entity("IfcSite", Name="Data Hall Site")
    building = model.create_entity("IfcBuilding", Name="Data Hall Building")
    storey = model.create_entity("IfcBuildingStorey", Name="Data Hall Storey")
    model.create_entity("IfcRelAggregates", RelatingObject=project, RelatedObjects=[site])
    model.create_entity("IfcRelAggregates", RelatingObject=site, RelatedObjects=[building])
    model.create_entity("IfcRelAggregates", RelatingObject=building, RelatedObjects=[storey])

    elements = []

    # Helper to create placement
    def create_simple_placement(x, y, z):
        point = model.create_entity("IfcCartesianPoint", Coordinates=[float(x), float(y), float(z)])
        axis2p = model.create_entity("IfcAxis2Placement3D", Location=point)
        return model.create_entity("IfcLocalPlacement", RelativePlacement=axis2p)

    # 2. Racks
    rows_y = [2000, 4400, 6800, 9200, 11600, 14000, 16400, 18800]
    for row_idx, ry in enumerate(rows_y):
        for i in range(16):
            rx = 1000 + i * 1500
            rack = model.create_entity("IfcFurniture", Name=f"Rack_{row_idx}_{i}")
            rack.ObjectPlacement = create_simple_placement(rx, ry, 0)
            elements.append(rack)

    # 3. CRAHs
    crahs_data = [(1000, 1000), (24500, 1000), (1000, 19000), (24500, 19000)]
    for cx, cy in crahs_data:
        crah = model.create_entity("IfcBuildingElementProxy", Name="CRAH")
        crah.ObjectPlacement = create_simple_placement(cx, cy, 0)
        elements.append(crah)

    # 4. PDUs
    pdus_data = [(13000, 0), (13000, 20000)]
    for px, py in pdus_data:
        pdu = model.create_entity("IfcBuildingElementProxy", Name="PDU")
        pdu.ObjectPlacement = create_simple_placement(px, py, 0)
        elements.append(pdu)

    # 5. Services
    service_names = ["Telecom Tray", "Busway", "Chilled Water Pipe"]
    for s_name in service_names:
        backbone_segments = []
        for i in range(10):
            seg = model.create_entity("IfcFlowSegment", Name=f"{s_name}_Backbone_{i}")
            seg.ObjectPlacement = create_simple_placement(i * 2500, 1000, 3000)
            elements.append(seg)
            backbone_segments.append(seg)
        
        for i in range(len(backbone_segments)-1):
            model.create_entity("IfcRelConnectsElements", 
                                RelatingElement=backbone_segments[i], 
                                RelatedElement=backbone_segments[i+1])

        # Branches to each row
        for row_y in rows_y:
            branch = model.create_entity("IfcFlowSegment", Name=f"{s_name}_Branch_{row_y}")
            branch.ObjectPlacement = create_simple_placement(1000, row_y, 3000)
            elements.append(branch)
            model.create_entity("IfcRelConnectsElements", 
                                RelatingElement=backbone_segments[0], 
                                RelatedElement=branch)
        
        # Branches to each CRAH
        for cx, cy in crahs_data:
            branch = model.create_entity("IfcFlowSegment", Name=f"{s_name}_CRAH_Branch_{cx}_{cy}")
            branch.ObjectPlacement = create_simple_placement(cx, cy, 3000)
            elements.append(branch)
            model.create_entity("IfcRelConnectsElements", 
                                RelatingElement=backbone_segments[0], 
                                RelatedElement=branch)

    # 6. Sprinklers
    for i in range(20):
        sprink = model.create_entity("IfcFlowTerminal", Name="Sprinkler Head")
        sprink.ObjectPlacement = create_simple_placement(i * 1000, i * 1000, 4000)
        elements.append(sprink)

    # 7. Relate all elements to storey
    model.create_entity("IfcRelContainedInSpatialStructure", RelatingStructure=storey, RelatedElements=elements)

    model.write(output_path)

if __name__ == "__main__":
    solve()
