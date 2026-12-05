static void rrc_CU_process_ue_context_modification_response(MessageDef *msg_p, instance_t instance)
{
  f1ap_ue_context_mod_resp_t *resp = &F1AP_UE_CONTEXT_MODIFICATION_RESP(msg_p);
  gNB_RRC_INST *rrc = RC.nrrrc[instance];
  rrc_gNB_ue_context_t *ue_context_p = rrc_gNB_get_ue_context(rrc, resp->gNB_CU_ue_id);
  if (!ue_context_p) {
    LOG_E(RRC, "could not find UE context for CU UE ID %u, aborting transaction\n", resp->gNB_CU_ue_id);
    return;
  }
  gNB_RRC_UE_t *UE = &ue_context_p->ue_context;
  if(resp->ebar_exchange.context && resp->ebar_exchange.context!=UE->ebar_deadline_context) {
    LOG_W(NR_RRC,"EBAR_MOD event=RESPONSE_REJECTED reason=old_context\n");return;
  }
  const bool failed_lane=UE->ebar_mod_failure.blocked
      && UE->ebar_mod_failure.assoc==msg_p->ittiMsgHeader.originInstance
      && UE->ebar_mod_failure.du==resp->gNB_DU_ue_id
      && UE->ebar_mod_failure.epoch==resp->ebar_exchange.epoch;
  /* A producer fence stops new execution and configuration, not facts about an
   * owner already dispatched.  Only a tagged retirement reaches the
   * owner/epoch/phase/dedup checks below.  This does not clear the lane or ledger. */
  const bool retirement_fact=resp->ebar_exchange.operation
      && resp->ebar_exchange.step==3 && !resp->du_to_cu_rrc_info;
  if(failed_lane && !retirement_fact) {
    LOG_W(NR_RRC,"EBAR_MOD event=RESPONSE_REJECTED reason=failed_lane\n");return;
  }


  if(resp->ebar_exchange.exchange && resp->ebar_exchange.epoch!=ebar_f1_association_epoch(msg_p->ittiMsgHeader.originInstance)) {
    LOG_E(NR_RRC,"EBAR_SC event=REPLY_REJECTED ue=%u reason=association_epoch\n",UE->rrc_ue_id);return;
  }
#ifndef MUT_E1
  /* Ordinary completion notification closes only its original exchange. It
   * cannot advance a subsequently prepared handover, even on the same tuple. */
  if(resp->ebar_exchange.ordinary_purpose==1 && !resp->ebar_exchange.operation) {
    LOG_A(NR_RRC,"EBAR_MOD_PURPOSE event=NOTIFICATION_ACK ue=%u exchange=%"PRIu64" configuration_changed=0\n",
          UE->rrc_ue_id,resp->ebar_exchange.exchange);
    return;
  }
#endif
#ifndef MUT_E2
  if(resp->ebar_exchange.ordinary_purpose==2) {
    nr_ho_source_cu_t *source=UE->ho_context?UE->ho_context->source:NULL;
    const bool owned=source && source->cell && source->ebar_command_token
      && resp->ebar_exchange.ho_command_token==source->ebar_command_token
      && msg_p->ittiMsgHeader.originInstance==source->cell->assoc_id
      && resp->gNB_DU_ue_id==source->du_ue_id;
    if(!owned){LOG_W(NR_RRC,"EBAR_MOD_PURPOSE event=OLD_COMMAND_REJECTED ue=%u\n",UE->rrc_ue_id);return;}
    source->ebar_command_token=0;
    LOG_A(NR_RRC,"EBAR_MOD_PURPOSE event=COMMAND_ACK ue=%u token=%"PRIu64" exchange=%"PRIu64"\n",
          UE->rrc_ue_id,resp->ebar_exchange.ho_command_token,resp->ebar_exchange.exchange);
  }
#endif
  if(resp->ebar_exchange.operation || UE->ebar_samecell.phase) {
    const f1_ue_data_t id=cu_get_f1_ue_data(UE->rrc_ue_id);
    const bool owned=msg_p->ittiMsgHeader.originInstance==UE->ebar_samecell.assoc
      && resp->gNB_DU_ue_id==UE->ebar_samecell.du && id.du_assoc_id==UE->ebar_samecell.assoc
      && id.secondary_ue==UE->ebar_samecell.du && UE->test_path_switch.nonce==UE->ebar_samecell.nonce
      && UE->test_path_switch.generation==UE->ebar_samecell.generation
      && resp->ebar_exchange.epoch==UE->ebar_samecell.epoch
#ifndef MUT_E3a
      && ebar_sc_accept(resp->ebar_exchange,UE->ebar_samecell.operation,UE->ebar_samecell.epoch,
                        UE->ebar_samecell.phase,&UE->ebar_samecell.responses_seen);
#else
      ; /* MUT_E3a: ebar_sc_accept() term dropped; the other owner terms stay */
#endif
    if(!owned){LOG_E(NR_RRC,"EBAR_SC event=REPLY_REJECTED ue=%u reason=owner\n",UE->rrc_ue_id);return;}
    LOG_A(NR_RRC,"EBAR_SC event=RESPONSE_CONSUMED ue=%u operation=%"PRIu64" exchange=%"PRIu64" step=%u phase=%u\n",
          UE->rrc_ue_id,resp->ebar_exchange.operation,resp->ebar_exchange.exchange,resp->ebar_exchange.step,UE->ebar_samecell.phase);
#ifndef MUT_E3b
    if(resp->ebar_exchange.step==1 && resp->du_to_cu_rrc_info) {
#else
    if(UE->ebar_samecell.phase==1 && resp->du_to_cu_rrc_info) {
#endif
      byte_array_t *cg=&resp->du_to_cu_rrc_info->cell_group_config;
      NR_CellGroupConfig_t *decoded=NULL;
      asn_dec_rval_t d=uper_decode_complete(NULL,&asn_DEF_NR_CellGroupConfig,(void **)&decoded,cg->buf,cg->len);
      bool valid=d.code==RC_OK && decoded && decoded->spCellConfig && decoded->spCellConfig->reconfigurationWithSync
        && decoded->spCellConfig->reconfigurationWithSync->newUE_Identity==UE->rnti;
      const nr_rrc_cell_container_t *pcell=rrc_get_pcell_for_ue(rrc,UE);
      if(valid){NR_ReconfigurationWithSync_t *sync=decoded->spCellConfig->reconfigurationWithSync;
        valid=pcell && pcell->info.cell_id==UE->ebar_samecell.cell && sync->spCellConfigCommon
          && sync->spCellConfigCommon->physCellId && *sync->spCellConfigCommon->physCellId==pcell->info.pci;}
      ASN_STRUCT_FREE(asn_DEF_NR_CellGroupConfig,decoded);
      if(!valid){LOG_E(NR_RRC,"EBAR_SC event=CONFIG_REJECTED ue=%u\n",UE->rrc_ue_id);return;}
      store_cgc(UE,cg);UE->ebar_samecell.phase=2;
      LOG_A(NR_RRC,"EBAR_SC event=FRESH_SYNC_CONFIG ue=%u rnti=%04x bytes=%zu\n",UE->rrc_ue_id,UE->rnti,cg->len);
      if(nr_rrc_trigger_standalone_rekey(rrc,UE,2,-1)!=0)
        LOG_E(NR_RRC,"EBAR_SC event=DISPATCH_FAILED ue=%u\n",UE->rrc_ue_id);
      return;
    }
#ifndef MUT_E3c
    if(resp->ebar_exchange.step==3 && !resp->du_to_cu_rrc_info) {
#else
    if(UE->ebar_samecell.phase==4 && !resp->du_to_cu_rrc_info) {
#endif
      nr_ebar_dl_samecell_retired(UE);
      LOG_A(NR_RRC,"EBAR_SC event=DU_RETIREMENT_RESPONSE ue=%u cell=%"PRIu64"\n",UE->rrc_ue_id,UE->ebar_samecell.cell);
      UE->ebar_samecell.phase=0;return;
    }
    LOG_I(NR_RRC,"EBAR_SC event=INTERMEDIATE_RESPONSE ue=%u phase=%u\n",UE->rrc_ue_id,UE->ebar_samecell.phase);
    return;
  }
  bool is_inter_cu_ho = UE->ho_context && UE->ho_context->source && !UE->ho_context->target;
  if (resp->drbs_len > 0) { // DRB to setup
    store_du_f1u_tunnel(resp->drbs, resp->drbs_len, UE);
    e1_send_bearer_updates(rrc, UE, resp->drbs_len, resp->drbs);
  } else if (is_inter_cu_ho) { // PDCP status request
    e1_request_pdcp_status(rrc, UE);
  }

  if (resp->du_to_cu_rrc_info) {
    byte_array_t *cgc = &resp->du_to_cu_rrc_info->cell_group_config;

    /* hack for interoperability with srsRAN: ignore cell group config if empty */
    /* cell group config is empty if buffer length is 2 and content is all 0 */
    bool cgc_is_empty = cgc->len == 2 && cgc->buf[0] == 0 && cgc->buf[1] == 0;
    if (!cgc_is_empty) {
      // Store the encoded CellGroupConfig for transparent forwarding
      store_cgc(UE, cgc);

      // Check if this is a re-establishment scenario by examining the CellGroupConfig
      bool is_reestablishment = rrc_detect_reestablishment(cgc);
      rrc_gNB_generate_dedicatedRRCReconfiguration(rrc, UE, is_reestablishment);
    } else {
      LOG_W(NR_RRC, "hack: UE %d: ignore empty CellGroupConfig in UEContextModificationResponse\n", UE->rrc_ue_id);
    }
  }

  // Reconfiguration should have been sent to the UE, so it will attempt the
  // handover. In the F1 case, update with new RNTI, and update secondary UE
  // association, so we can receive the new UE from the target DU (in N2/Xn,
  // nothing is to be done, we wait for confirmation to release the UE in the
  // CU/DU)
#ifndef MUT_E4
  if (resp->ebar_exchange.ordinary_purpose==2 && UE->ho_context && UE->ho_context->target && UE->ho_context->source) {
#else
  if (UE->ho_context && UE->ho_context->target && UE->ho_context->source) {
#endif
    nr_ho_source_cu_t *source_ctx = UE->ho_context->source;
    DevAssert(source_ctx->old_rnti == UE->rnti);
    nr_rrc_apply_target_context(UE);
    /* Update cell association after handover */
    if (!nr_rrc_update_cell_assoc_after_ho(UE)) {
      return;
    }
  }
}
