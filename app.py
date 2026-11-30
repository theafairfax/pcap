"""Run with: streamlit run app.py"""
import hashlib
from pathlib import Path
import numpy as np
import pandas as pd
import streamlit as st
from neuron_compare.recordings import load_recording
from neuron_compare.core import Settings, count_spikes, first_event, metrics, MARKERS
from neuron_compare.references import load_collection
from neuron_compare.plotting import overlay
from neuron_compare.supabase_library import catalog, fetch_event, validate_browser_key

ROOT=Path(__file__).resolve().parent
st.set_page_config(page_title='Patch Clamp Analysis Platform',page_icon='〰️',layout='wide')
st.title('Patch Clamp Analysis Platform')
st.caption('Visualize AP/AHP kinetics, export batch measurements, and compare groups.')


@st.cache_data(max_entries=2,show_spinner='Reading recording…')
def read_recording(data,name,channel):
    return load_recording(data,name,channel)


@st.cache_data(max_entries=16,show_spinner=False)
def analyze(sweep,settings):
    return first_event(sweep,settings)


@st.cache_data(max_entries=4,show_spinner=False)
def read_references(path,mtime):
    return load_collection(path)


@st.cache_data(max_entries=2,ttl=60,show_spinner='Reading reference catalog…')
def read_cloud_catalog(url,key):
    return catalog(url,key)


@st.cache_data(max_entries=32,ttl=3600,show_spinner='Loading selected reference…')
def read_cloud_event(url,key,row):
    return fetch_event(url,key,row)


def step_reference(delta,total):
    st.session_state['reference_index']=(st.session_state.get('reference_index',0)+delta)%total


def render_visualizer():
    with st.sidebar:
        st.header('Your neuron')
        upload=st.file_uploader('Rheobase recording',type=['abf','axgd','axgx'],accept_multiple_files=False)
        demo=st.checkbox('Try a synthetic example',value=upload is None)
        compare_reference=st.toggle('Compare with reference neuron',value=False,
                                    help='Enable reference collection controls and overlay a second neuron.')
        with st.expander('Adjust analysis'):
            st.caption('Current-clamp step protocols only. Verify the highlighted injection window against the trace.')
            channel=st.number_input('Voltage channel rank (0-based)',0,32,0,help='Rank among voltage channels, not the ADC channel number.')
            height=st.number_input('Minimum AP peak (mV)',value=-10.)
            prominence=st.number_input('Minimum prominence (mV)',min_value=0.,value=20.)
            dvdt=st.number_input('Onset dV/dt (mV/ms)',min_value=.1,value=20.)
            ahp_window=st.number_input('Captured recovery after AP peak (ms)',min_value=1.,value=50.,help='Limits captured waveform and recovery measurements. AHP trough detection stops at most 40 ms after AP half-fall, or earlier at the capture boundary.')
            custom=st.checkbox('Set injection window manually')
            start=st.number_input('Injection start (ms)',min_value=0.,value=100.,disabled=not custom)
            end=st.number_input('Injection end (ms)',min_value=0.,value=600.,disabled=not custom)
            normalize=st.checkbox('Normalize amplitude',help='Threshold becomes zero; the event magnitude becomes one. Time is never stretched.')
            highlight=st.selectbox('Highlight dynamic',['All markers']+list(MARKERS))
        settings=Settings(height=height,prominence=prominence,dvdt_threshold=dvdt,ahp_window_ms=ahp_window,
                          start_ms=start if custom else None,end_ms=end if custom else None)

    ref=None
    references=[]
    pool=[]
    remote=False
    user_uploaded=False
    if compare_reference:
        paths=sorted((ROOT/'references').glob('*.json'))
        try:
            cloud_config=dict(st.secrets.get('supabase',{}))
        except FileNotFoundError:
            cloud_config={}
        cloud_url=cloud_config.get('url','')
        cloud_key=cloud_config.get('publishable_key','')
        options=paths+(['Supabase library'] if cloud_url and cloud_key else [])+['User Uploaded']
        try:
            with st.sidebar:
                st.header('Reference collection')
                path=st.selectbox('Collection',options,format_func=lambda p:p.stem if isinstance(p,Path) else p)
            remote=path=='Supabase library'
            user_uploaded=path=='User Uploaded'
            if user_uploaded:
                with st.sidebar:
                    reference_upload=st.file_uploader('Reference rheobase recording',type=['abf','axgd','axgx'],
                                                     accept_multiple_files=False,key='reference_upload')
                    reference_channel=st.number_input('Reference voltage channel rank (0-based)',0,32,0,
                                                      help='Rank among voltage channels in the reference recording.')
                    st.caption('Both recordings use the settings in Adjust analysis. Each selected sweep contributes its first AP and AHP.')
                if reference_upload is None:
                    st.info('Upload a reference rheobase recording to compare with your neuron.'); return
                reference_data=reference_upload.getvalue()
                reference_identity=hashlib.sha256(reference_data).hexdigest()[:12]
                reference_sweeps=read_recording(reference_data,reference_upload.name,int(reference_channel))
                reference_counts=[count_spikes(s,settings) for s in reference_sweeps]
                reference_default=next((i for i,n in enumerate(reference_counts) if n),0)
                reference_selected=st.sidebar.selectbox('Reference sweep',range(len(reference_sweeps)),index=reference_default,
                    format_func=lambda i:f'Sweep {reference_sweeps[i].index} · {reference_counts[i]} eligible APs',
                    key='reference_sweep_'+reference_identity)
                reference_event=analyze(reference_sweeps[reference_selected],settings)
                reference_event['metadata'].update(label=reference_upload.name,source='User Uploaded',id=reference_identity)
                references=[reference_event]
            elif remote:
                validate_browser_key(cloud_key)
                if st.sidebar.button('Refresh cloud library'):
                    read_cloud_catalog.clear()
                    read_cloud_event.clear()
                references=read_cloud_catalog(cloud_url,cloud_key)
            else:
                references=read_references(str(path),path.stat().st_mtime_ns)
        except Exception as err:
            st.error(f'Could not read reference collection: {err}'); return
        if not references:
            st.info('This reference collection is empty. Prepare and upload qualifying cells, then refresh.'); return
    
    query=None
    if upload is not None:
        try:
            sweeps=read_recording(upload.getvalue(),upload.name,int(channel))
            counts=[count_spikes(s,settings) for s in sweeps]
            default=next((i for i,n in enumerate(counts) if n),0)
            identity=hashlib.sha256(upload.getvalue()).hexdigest()[:12]
            selected=st.sidebar.selectbox('Sweep',range(len(sweeps)),index=default,
                        format_func=lambda i:f'Sweep {sweeps[i].index} · {counts[i]} eligible APs',key='sweep_'+identity)
            sw=sweeps[selected]
            query=analyze(sw,settings)
            query['metadata'].update(label=upload.name,source='Your upload',id=identity)
            with st.expander('Check source sweep'):
                import plotly.graph_objects as go
                fig=go.Figure(go.Scatter(x=sw.time[::max(1,len(sw.time)//20000)]*1000,
                                        y=sw.voltage[::max(1,len(sw.time)//20000)],line=dict(color='#111827')))
                meta=query['metadata']
                fig.add_vrect(x0=meta['injection_start_ms'],x1=meta['injection_end_ms'],fillcolor='#14b8a6',opacity=.12,line_width=0)
                fig.add_vrect(x0=meta['ap_selection_end_ms'],x1=meta['injection_end_ms'],fillcolor='#dc2626',opacity=.18,line_width=0)
                fig.update_layout(xaxis_title='Sweep time (ms)',yaxis_title='Vm (mV)',height=280)
                st.plotly_chart(fig,width='stretch')
                st.caption(meta['window_source']+f'. Analysis uses the first eligible AP before the red final-quarter region. Without current timing, set the injection window manually. AHP trough searches end {settings.ahp_trough_window_ms:g} ms after AP half-fall, or earlier at the next AP onset, window end, or capture limit.')
        except Exception as err:
            st.warning(str(err)); return
    elif demo:
        from scripts.make_demo import demo_event
        query=demo_event(.9,10,'Your synthetic example')
        st.info('Synthetic demonstration: these waveforms have no biological cell-type labels.')
    else:
        st.info('Upload one ABF or AXGD/AXGX rheobase recording to begin.'); return

    if compare_reference:
        left,right=st.columns([3,1],gap='large')
    else:
        left=st.container()
        right=None
    if compare_reference:
        with right:
            if user_uploaded:
                st.subheader('Uploaded reference')
                pool=references
                idx=0
                ref=references[0]
                st.write(ref['metadata']['label'])
            else:
                st.subheader('Browse neurons')
                species=st.selectbox('Species',['All']+sorted({str(r['metadata'].get('species') or 'Unknown') for r in references}))
                species_pool=[r for r in references if species=='All' or str(r['metadata'].get('species') or 'Unknown')==species]
                regions=['All']+sorted({str(r['metadata'].get('region') or 'Unknown') for r in species_pool})
                if st.session_state.get('reference_region','All') not in regions:
                    st.session_state['reference_region']='All'
                region=st.selectbox('Region',regions,key='reference_region')
                pool=[r for r in species_pool if region=='All' or str(r['metadata'].get('region') or 'Unknown')==region]
                pool_key=(str(path),species,region)
                if st.session_state.get('pool_key')!=pool_key:
                    st.session_state['pool_key']=pool_key; st.session_state['reference_index']=0
                st.session_state['reference_index']=min(st.session_state.get('reference_index',0),len(pool)-1)
                a,b=st.columns(2)
                a.button('← Previous',on_click=step_reference,args=(-1,len(pool)),width='stretch')
                b.button('Next →',on_click=step_reference,args=(1,len(pool)),width='stretch')
                idx=st.selectbox('Reference neuron',range(len(pool)),format_func=lambda i:pool[i]['metadata']['label'],key='reference_index')
                selected_reference=pool[idx]
                if remote:
                    try:
                        ref=read_cloud_event(cloud_url,cloud_key,selected_reference)
                    except Exception as err:
                        st.error(f'Could not load selected reference: {err}'); return
                else:
                    ref=selected_reference
            meta=ref['metadata']
            st.caption(f'{idx+1} of {len(pool)}')
            if meta.get('synthetic'):
                st.warning('Synthetic example — not an Allen neuron.')
            st.write(meta.get('species') or 'Unknown species')
            st.write(meta.get('region','Unknown region'))
            st.write(meta.get('cell_type','Unspecified cell label'))
            st.caption(f"Source: {meta.get('source','Unknown')} · Sweep {meta.get('sweep','?')}")
            if meta.get('source_url'):
                st.link_button('Source recording',meta['source_url'])
            with st.expander('Reference provenance'):
                st.json(meta)
    with left:
        view=st.radio('Waveform',['AP spike','AHP'],horizontal=True)
        block='SPIKE' if view=='AP spike' else 'AHP'
        align_choice=st.radio('Align traces at',['Peak / trough','Onset'],horizontal=True,
                              help='Both traces place their own AP peak (or AHP trough) or event onset at 0 ms.')
        alignment='Event location' if align_choice=='Peak / trough' else 'Event onset'
        st.plotly_chart(overlay(query,ref,[] if remote else pool,block,alignment,normalize,highlight),
                        width='stretch',key='overlay')
        st.caption(('Black: your neuron · Gray: reference · Solid markers: yours · Dashed markers: reference. ' if compare_reference else 'Black: your neuron. ') + 'The AP view shows 2 ms before onset to 3 ms after AP half-fall; the AHP view extends to the trough, detected rebound peak and 25% and 50% recovery markers when available, limited to captured samples. Each trace uses its own landmarks; axes fit the displayed pair.')
        for event,label in ([(query,'Your neuron'),(ref,'Reference')] if compare_reference else [(query,'Your neuron')]):
            if not all(np.isfinite(event['measurements'].get(k,np.nan)) for k in ('SPIKE Onset (ms)','SPIKE Half fall (ms)')):
                st.warning(label+': waveform display requires resolved AP onset and half-fall.')
            if block=='AHP' and not np.isfinite(event['measurements']['AHP Location (ms)']):
                st.warning(label+' AHP is unresolved: '+event['measurements'].get('Status','No trough found'))
            elif block=='AHP' and not np.isfinite(event['measurements']['AHP Width (ms)']):
                st.caption(label+': AHP recovery is truncated; width is unavailable.')
            if alignment=='Event onset' and not np.isfinite(event['measurements'].get(f'{block} Onset (ms)',np.nan)):
                st.caption(label+': onset alignment is unavailable.')
            if block=='SPIKE' and not np.isfinite(event['measurements'].get('SPIKE Onset (ms)',np.nan)):
                st.warning(label+': AP onset is unresolved; onset-dependent dynamics are unavailable. Adjust the dV/dt threshold if appropriate.')
            if normalize and not np.isfinite(event['measurements'].get('AP amplitude (mV)' if block=='SPIKE' else 'AHP amplitude from threshold (mV)',np.nan)):
                st.caption(label+': normalized waveform is unavailable because event amplitude is unresolved.')
        if compare_reference and query['settings'] != ref['settings']:
            st.caption('The upload and reference use different detection/window settings. Reference settings are preserved in its collection; regenerate it to match if needed.')
        qm=metrics(query,block)
        if compare_reference:
            rm=metrics(ref,block)
            rows=[{'Dynamic':k,'Your neuron':qm[k],'Reference':rm.get(k,np.nan),'Reference − yours':rm.get(k,np.nan)-v} for k,v in qm.items()]
        else:
            rows=[{'Dynamic':k,'Your neuron':v} for k,v in qm.items()]
        numeric_columns=['Your neuron','Reference','Reference − yours'] if compare_reference else ['Your neuron']
        st.dataframe(pd.DataFrame(rows).style.format(precision=4,na_rep='Unresolved',subset=numeric_columns),hide_index=True,width='stretch')
        with st.expander('Absolute and relative marker times'):
            rows=[]
            for event,label in ([(query,'Your neuron'),(ref,'Reference')] if compare_reference else [(query,'Your neuron')]):
                r=event['measurements']; origin=r[f'{block} Location (ms)']
                for marker in MARKERS:
                    value=r.get(f'{block} {marker} (ms)',np.nan)
                    rows.append({'Neuron':label,'Marker':marker,'Sweep time (ms)':value,'Relative to event location (ms)':value-origin})
            st.dataframe(pd.DataFrame(rows),hide_index=True,width='stretch')
    if compare_reference:
        st.caption('Compare electrophysiological phenotypes. Reference labels describe their source evidence; waveform similarity does not establish molecular identity.')


visualizer_tab,bulk_tab,groups_tab=st.tabs(['Kinetics Visualizer','Bulk Kinetics','Compare Groups'])
with visualizer_tab:
    st.subheader('Kinetics Visualizer')
    render_visualizer()
from neuron_compare.bulk_ui import render_bulk, render_groups
with bulk_tab:
    batch=render_bulk()
with groups_tab:
    render_groups(batch)
