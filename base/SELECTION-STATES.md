# OpenXSI for Blender 0.40

Selection-panel state now follows one shared model, checked against the live Softimage panel and Autodesk selection documentation.

- Object/Point/Edge/Polygon have exclusive primary highlights. Center operates on object origins, clears the primary highlight while active, and is disabled in component modes. Choosing a primary mode clears Center.
- Group becomes Cluster in component modes and retains an independent toggle. Blender equivalents expand selected objects through their collections, or selected mesh points through vertex-group membership. Edge/face clusters are approximated via complete selected member vertices, not native XSI typed clusters.
- The lower selector remembers its label across primary-mode changes. Its main area highlights only while the remembered filter is active; its triangle alone opens the white popup.
- The large Select icon reactivates the native selection tool without changing the current mode/filter.
- The name display is empty for no selection, shows the selected object's name for one object, and Multi (N) for multiple objects. The second field lists selected component indices and is blank in Object mode. Component counts use the active vertex/edge/face domain. Display fields are read-only; Softimage wildcard selection text entry is not implemented.
- Standard primary-mode changes clear temporary object-type picking restrictions.

Validation: 32 ordered mode/group transitions; Center transitions; empty pending choices; remembered filter highlights; domain-specific edge count and indices; multiple/empty object labels; Select tool mode preservation; point-cluster expansion. Existing component-coordinate and Sample menu regressions pass. Live GUI confirmed Point highlight, lower Point highlight, Cluster label, and disabled Center. Previous releases preserved.

References: https://download.autodesk.com/global/docs/softimage2012/en_us/userguide/files/selecting_SelectionBasics.htm and https://download.autodesk.com/global/docs/Softimage2014/en_us/userguide/files/components_Clusters.htm

