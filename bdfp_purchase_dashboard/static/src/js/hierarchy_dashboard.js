/** @odoo-module **/

import { registry } from "@web/core/registry";
import { Component, onWillStart, useState } from "@odoo/owl";
import { useService } from "@web/core/utils/hooks";

class UserRoleHierarchyDashboard extends Component {
    setup() {
        this.orm = useService("orm");
        this.action = useService("action");
        this.state = useState({
            hierarchyData: null,
            loading: true,
            expandedNodes: new Set(),
        });

        onWillStart(async () => {
            await this.loadHierarchyData();
        });
    }

    async loadHierarchyData() {
        try {
            const headOffice = await this.orm.searchRead(
                "res.company",
                [["is_head_office", "=", true]],
                ["id", "name", "region_count", "area_count"],
                { limit: 1 }
            );

            if (headOffice.length === 0) {
                this.state.hierarchyData = null;
                this.state.loading = false;
                return;
            }

            const regions = await this.orm.searchRead(
                "region.region",
                [["company_id", "=", headOffice[0].id]],
                ["id", "name", "area_count", "company_id"]
            );

            const areas = await this.orm.searchRead(
                "area.area",
                [["company_id", "=", headOffice[0].id]],
                ["id", "name", "region_id", "cc_count"]
            );

            const chillingCenters = await this.orm.searchRead(
                "res.company",
                [["is_chilling_center", "=", true]],
                ["id", "name", "cc_code", "area_id"]
            );

            const hierarchyData = {
                ...headOffice[0],
                type: "head_office",
                regions: regions.map(region => ({
                    ...region,
                    type: "region",
                    areas: areas
                        .filter(area => area.region_id[0] === region.id)
                        .map(area => ({
                            ...area,
                            type: "area",
                            chillingCenters: chillingCenters.filter(
                                cc => cc.area_id && cc.area_id[0] === area.id
                            ).map(cc => ({
                                ...cc,
                                type: "chilling_center"
                            }))
                        }))
                }))
            };

            this.state.hierarchyData = hierarchyData;
            this.state.loading = false;
        } catch (error) {
            console.error("Error loading hierarchy data:", error);
            this.state.loading = false;
        }
    }

    toggleNode(nodeId) {
        if (this.state.expandedNodes.has(nodeId)) {
            this.state.expandedNodes.delete(nodeId);
        } else {
            this.state.expandedNodes.add(nodeId);
        }
    }

    isExpanded(nodeId) {
        return this.state.expandedNodes.has(nodeId);
    }

    expandAll() {
        const data = this.state.hierarchyData;
        if (!data) return;

        this.state.expandedNodes.add(`head_office_${data.id}`);
        data.regions.forEach(region => {
            this.state.expandedNodes.add(`region_${region.id}`);
            region.areas.forEach(area => {
                this.state.expandedNodes.add(`area_${area.id}`);
            });
        });
    }

    collapseAll() {
        this.state.expandedNodes.clear();
    }

    async openRecord(model, id) {
        await this.action.doAction({
            type: "ir.actions.act_window",
            res_model: model,
            res_id: id,
            views: [[false, "form"]],
            target: "current",
        });
    }

    getIcon(type) {
        const icons = {
            head_office: "fa-building",
            region: "fa-map-marker",
            area: "fa-map",
            chilling_center: "fa-snowflake-o"
        };
        return icons[type] || "fa-circle";
    }

    getColor(type) {
        const colors = {
            head_office: "#1f77b4",
            region: "#ff7f0e",
            area: "#2ca02c",
            chilling_center: "#d62728"
        };
        return colors[type] || "#333";
    }
}

UserRoleHierarchyDashboard.template = "user_role_hierarchy.Dashboard";

registry.category("actions").add("user_role_hierarchy_tag", UserRoleHierarchyDashboard);