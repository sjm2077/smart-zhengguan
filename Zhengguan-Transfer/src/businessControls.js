import {
  ElAvatar, ElCard, ElCol, ElCollapse, ElCollapseItem, ElDatePicker,
  ElDescriptions, ElDescriptionsItem, ElDialog, ElDrawer, ElDropdown,
  ElDropdownItem, ElDropdownMenu, ElEmpty, ElIcon, ElMenu, ElMenuItem,
  ElOption, ElOptionGroup, ElPagination, ElPopover, ElProgress, ElRadioButton,
  ElRadioGroup, ElResult, ElRow, ElSelect, ElSkeleton, ElStep, ElSteps,
  ElSubMenu, ElTabPane, ElTable, ElTableColumn, ElTabs, ElTag, ElTree,
  ElUpload, ElLoading, ElMessageBox,
} from 'element-plus'

export default {
  install(app) {
    for (const component of [
      ElAvatar, ElCard, ElCol, ElCollapse, ElCollapseItem, ElDatePicker,
      ElDescriptions, ElDescriptionsItem, ElDialog, ElDrawer, ElDropdown,
      ElDropdownItem, ElDropdownMenu, ElEmpty, ElIcon, ElMenu, ElMenuItem,
      ElOption, ElOptionGroup, ElPagination, ElPopover, ElProgress, ElRadioButton,
      ElRadioGroup, ElResult, ElRow, ElSelect, ElSkeleton, ElStep, ElSteps,
      ElSubMenu, ElTabPane, ElTable, ElTableColumn, ElTabs, ElTag, ElTree, ElUpload,
    ]) app.component(component.name, component)
    app.use(ElLoading)
    app.use(ElMessageBox)
  },
}
