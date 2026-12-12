"""
seed_demo — Prepara o ambiente de demonstração do SAV com um único comando:
usuários (solicitante, chefe/aprovador e SOF), veículo e motorista de exemplo.
Uso: python manage.py seed_demo
"""
from datetime import date, timedelta
from django.contrib.auth.models import User
from django.core.management.base import BaseCommand

from decimal import Decimal

from apps.users.models import UserProfile, Favorecido
from apps.fleet.models import Vehicle, Driver, Fueling
from apps.travel_requests.models import (
    TravelRequest, Destination, ResearchActivity, ResearchProject,
    FundingAgency, Sponsor, BudgetLine, BudgetMovement,
)
from apps.travel_requests.servicos import garantir_fluxo_padrao
from apps.travel_requests.sdp_models import (
    SdpApprovalRule, TravelAgency, TravelObjective, QuotaType, UnitQuota,
    TransportRequest, Invoice, CreditRequest, CreditLetter,
)
from apps.travel_requests.sdp_servico import preencher_carta, proximo_numero
from apps.fleet.models import VehicleMaintenance
from decimal import Decimal as D

# Pessoas fictícias (representam o banco de favorecidos do SAGU): 5 empregados + 5 colaboradores
DEMO_FAVORECIDOS = [
    # (nome, vínculo, matrícula, cpf, unidade, cargo, chefe)
    ('Cassio Duarte Oliveira', 'EMPLOYEE', '324308', '635.491.585-72', 'CNPMF', 'Analista', 'Francisco Ferraz Laranjeira Barbosa'),
    ('Ana Paula Menezes', 'EMPLOYEE', '318742', '028.114.775-30', 'CNPMF', 'Pesquisadora', 'Francisco Ferraz Laranjeira Barbosa'),
    ('Bruno Carvalho Lima', 'EMPLOYEE', '321905', '113.556.884-01', 'CNPMF', 'Analista', 'Marcos Andrade'),
    ('Carla Souza Ribeiro', 'EMPLOYEE', '309887', '954.207.331-15', 'CNPMF', 'Técnica', 'Francisco Ferraz Laranjeira Barbosa'),
    ('Diego Fonseca Alves', 'EMPLOYEE', '327410', '471.882.660-99', 'CNPMF', 'Pesquisador', 'Marcos Andrade'),
    ('Eduarda Nunes Prado', 'COLLABORATOR', 'COL-1001', '660.339.212-48', 'UFRB', 'Bolsista', 'Ana Paula Menezes'),
    ('Gustavo Henrique Teixeira', 'COLLABORATOR', 'COL-1002', '389.550.147-72', 'UFRB', 'Estagiário', 'Bruno Carvalho Lima'),
    ('Helena Martins Rocha', 'COLLABORATOR', 'COL-1003', '744.128.900-55', 'IF Baiano', 'Bolsista', 'Carla Souza Ribeiro'),
    ('Igor Ramos Cardoso', 'COLLABORATOR', 'COL-1004', '201.663.478-12', 'UFRB', 'Colaborador Externo', 'Diego Fonseca Alves'),
    ('Juliana Freitas Barros', 'COLLABORATOR', 'COL-1005', '558.907.334-20', 'Fundecitrus', 'Pesquisadora Visitante', 'Ana Paula Menezes'),
]

# Atividades de pesquisa / Plano de Ação (tela 'Atividades' do SAGU):
# (número, título, responsável, saldo) — vigência padrão 2026 no seed
DEMO_ATIVIDADES = [
    ('10.25.11.001.00.03.008', 'Investigação de alterações moleculares associadas à criopreservação', 'Cassio Duarte Oliveira', 15230.50),
    ('10.25.11.001.00.03.007', 'Crioterapia em variedades comerciais de abacaxi e acessos do BAG Abacaxi para a remoção do complexo viral PMWaV.', 'Cassio Duarte Oliveira', 8750.00),
    ('10.25.12.002.00.02.007', 'A7 - Seleção e avaliação de fontes de dados para treino dos modelos no tema "Cultura da Mandioca"', 'Cassio Duarte Oliveira', 42100.00),
    ('10.25.13.003.00.01.002', 'Manejo integrado de pragas em fruteiras tropicais no Recôncavo Baiano', 'Cassio Duarte Oliveira', 12000.00),
    ('10.25.12.002.00.02.008', 'A8 - Seleção e elaboração de perguntas e respostas para validação e avaliação dos modelos no tema "Cultura da Mandioca"', 'Ana Paula Menezes', 5300.00),
    ('10.25.14.004.00.05.011', 'Avaliação de genótipos de mandioca tolerantes ao déficit hídrico', 'Bruno Carvalho Lima', 9900.00),
    ('13.50.14.026.00.01.002', 'Atividades de Rotina/Gestão', 'Pedro Canna Brazil Ramos', 845372.84),
]

DEMO_USERS = [
    # (username, senha, nome, matrícula, papel, supervisor_username)
    ('cassio', 'sav@2026', 'Cassio Duarte Oliveira', '324308', 'ADMIN', 'chefe'),
    ('chefe',  'sav@2026', 'Francisco Laranjeira',   '302856', 'SUPERVISOR', None),
    ('sof',    'sav@2026', 'Luciene Almeida Souza',  '310001', 'FINANCE', None),
    ('chadm',  'sav@2026', 'Marcos Andrade (CHADM)', '320002', 'CHADM', None),
    ('sil',    'sav@2026', 'Rita Barros (SIL/Frota)', '330003', 'SIL', None),
    ('ordenador', 'sav@2026', 'Ordenador de Despesa (exemplo)', '340004', 'DIRECTOR', None),
]


def _grupo_exemplo(profiles, atividades):
    """Três pessoas fictícias no mesmo carro, uma com volta um dia antes."""
    from apps.travel_requests.grupo_servico import criar_grupo
    from apps.travel_requests.models import GrupoViagem

    objetivo = '[EXEMPLO] Visita conjunta ao campo em Governador Mangabeira'
    existente = GrupoViagem.objects.filter(objective=objetivo).first()
    if existente:
        if atividades:
            for membro in existente.membros.select_related('travel_request'):
                viagem = membro.travel_request
                if viagem.research_activity_id is None:
                    viagem.research_activity = atividades[0]
                    viagem.cost_type = 'EMBRAPA_COST'
                    viagem.save(update_fields=['research_activity', 'cost_type', 'updated_at'])
        return
    if not atividades or 'cassio' not in profiles:
        return
    saida = date.today() + timedelta(days=40)
    while saida.weekday() != 1:
        saida += timedelta(days=1)
    volta = saida + timedelta(days=2)
    ativ = str(atividades[0].id)
    criar_grupo(profiles['cassio'], {
        'origin_city': 'Cruz das Almas',
        'origin_state': 'BA',
        'destination_city': 'Governador Mangabeira',
        'destination_state': 'BA',
        'itinerary': 'Cruz das Almas — Governador Mangabeira — Cruz das Almas',
        'departure_date': saida.isoformat(),
        'return_date': volta.isoformat(),
        'departure_time': '07:30',
        'return_time': '17:00',
        'transport_means': 'ROAD',
        'trip_type': 'EMBRAPA_NO_SLT',
        'objective': objetivo,
        'is_example': True,
        'viajantes': [
            {
                'full_name': 'Cassio Duarte Oliveira',
                'cpf': '635.491.585-72',
                'email': 'cassio@embrapa.br',
                'registration_number': '324308',
                'daily_quantity': '2.5',
                'daily_rate': '128.00',
                'advances': [{'nature': 'URBAN_TRANSPORT', 'value': '60.00'}],
                'research_activity': ativ,
                'sdp_number': 'CNPMF-000901/2026',
                'conduz': True,
            },
            {
                'full_name': 'Ana Paula Menezes',
                'cpf': '028.114.775-30',
                'email': 'ana@embrapa.br',
                'registration_number': '318742',
                'daily_quantity': '2.0',
                'daily_rate': '128.00',
                'return_date': (volta - timedelta(days=1)).isoformat(),
                'advances': [{'nature': 'URBAN_TRANSPORT', 'value': '40.00'}],
                'estimated_ticket': '150.00',
                'research_activity': ativ,
                'sdp_number': 'CNPMF-000902/2026',
                'payment_order': '2026OB000321',
            },
            {
                'full_name': 'Bruno Carvalho Lima',
                'cpf': '113.556.884-01',
                'email': 'bruno@embrapa.br',
                'registration_number': '321905',
                'daily_quantity': '2.5',
                'daily_rate': '128.00',
                'research_activity': ativ,
                'sdp_number': 'CNPMF-000903/2026',
            },
        ],
    })


class Command(BaseCommand):
    help = 'Cria usuários, veículo e motorista de demonstração para testar o SAV.'

    def handle(self, *args, **options):
        profiles = {}
        for username, pwd, name, mat, role, _sup in DEMO_USERS:
            user, created = User.objects.get_or_create(username=username)
            if created:
                user.set_password(pwd)
                user.save()
            profile, _ = UserProfile.objects.get_or_create(
                user=user,
                defaults={
                    'full_name': name,
                    'email': f'{username}@embrapa.br',
                    'registration_number': mat,
                    'profile_role': role,
                    'unit': 'CNPMF',
                },
            )
            profiles[username] = profile

        # vínculo de supervisão (o chefe aprova as viagens do cassio)
        for username, _, _, _, _, sup in DEMO_USERS:
            if sup:
                profiles[username].supervisor = profiles[sup]
                profiles[username].save(update_fields=['supervisor', 'updated_at'])

        veiculo, _ = Vehicle.objects.get_or_create(
            plate='EMB2A26',
            defaults={'model': 'Fiat Toro 4x4', 'year': 2024, 'is_cargo': False, 'seats': 5, 'is_example': True},
        )
        if not veiculo.is_example or veiculo.seats != 5:
            veiculo.is_example = True
            veiculo.seats = 5
            veiculo.save(update_fields=['is_example', 'seats', 'updated_at'])
        Vehicle.objects.get_or_create(
            plate='EMB0C26',
            defaults={
                'model': 'Gol 1.0 (exemplo, 2 lugares)', 'year': 2019,
                'is_cargo': False, 'seats': 2, 'is_example': True,
            },
        )
        motorista, _ = Driver.objects.get_or_create(
            cnh_number='00123456789',
            defaults={'name': '[EXEMPLO] José dos Santos (SLT)', 'cnh_expiry': date(2029, 12, 31),
                      'is_embrapa': False, 'is_example': True},
        )
        Fueling.objects.get_or_create(
            vehicle=veiculo, notes='[EXEMPLO] Abastecimento de demonstração',
            defaults={
                'fueled_at': date.today(), 'fuel_type': 'DIESEL',
                'liters': Decimal('40.00'), 'unit_price': Decimal('6.19'),
                'total_value': Decimal('247.60'), 'odometer_km': 15230,
                'station': 'Posto exemplo — Cruz das Almas', 'is_example': True,
            },
        )

        # Favorecidos (banco de pessoas do SAGU) — recria o conjunto fictício
        Favorecido.objects.all().delete()
        for nome, vinculo, mat, cpf, unidade, cargo, chefe in DEMO_FAVORECIDOS:
            Favorecido.objects.create(
                full_name=nome, person_type=vinculo, registration_number=mat,
                cpf=cpf, unit=unidade, position=cargo, chief_name=chefe or '',
                email=f"{nome.split()[0].lower()}@embrapa.br",
                address='Rua Embrapa, s/n - Cruz das Almas/BA',
                bank_info='Banco do Brasil - Ag. 0000-0 C/C 00000-0',
                is_example=True,
            )
        Favorecido.objects.create(
            full_name='[EXEMPLO] Usuário liberado', person_type='RELEASED',
            registration_number='LIB-9001', cpf='000.000.000-00', unit='CNPMF',
            position='Colaborador eventual', is_example=True,
            email='liberado.exemplo@embrapa.br',
        )

        # Favorecido do exemplo real (documentos AV/PCV) — dados exatos
        Favorecido.objects.create(
            full_name='FRANCISCO FERRAZ LARANJEIRA BARBOSA', person_type='EMPLOYEE',
            registration_number='302856', cpf='558.989.805-63', unit='CNPMF',
            position='Chefe Geral', chief_name='FRANCISCO FERRAZ LARANJEIRA BARBOSA',
            email='francisco@embrapa.br', address='Cruz das Almas/BA',
            bank_info='Banco do Brasil - Ag. 04146 C/C 00000101893',
            is_example=True,
        )

        # Atividades de pesquisa / Plano de Ação (recria o conjunto fictício)
        TravelRequest.objects.filter(research_activity__isnull=False).update(research_activity=None)
        BudgetMovement.objects.filter(line__is_example=True).delete()
        BudgetLine.objects.filter(is_example=True).delete()
        ResearchActivity.objects.all().delete()
        for code, titulo, responsavel, saldo in DEMO_ATIVIDADES:
            atividade = ResearchActivity.objects.create(
                code=code, description=f'[EXEMPLO] {titulo}', responsible=responsavel,
                start_date=date(2026, 1, 1), end_date=date(2026, 12, 31),
                balance=saldo, is_example=True,
            )
            BudgetLine.objects.create(
                code=f'EX-{code}',
                name=f'[EXEMPLO] {titulo[:180]}',
                activity=atividade,
                action_plan=code,
                cost_center='CC-CNPMF-EXEMPLO',
                funding_source='1000000000',
                executing_unit='CNPMF',
                fiscal_year=2026,
                authorized_amount=Decimal(str(saldo)),
                alert_percent=20,
                is_example=True,
            )

        # Viagem de exemplo para o solicitante — dá onde abrir a requisição de veículo
        DEMO_OBJECTIVE = '[EXEMPLO] Reunião técnica em Brasília (viagem de demonstração)'
        dest, _ = Destination.objects.get_or_create(
            city='Brasília', defaults={'state': 'DF'},
        )
        if not TravelRequest.objects.filter(
            requester=profiles['cassio'], objective=DEMO_OBJECTIVE,
        ).exists():
            TravelRequest.objects.create(
                requester=profiles['cassio'],
                employee_type=TravelRequest.EmployeeType.EMPLOYEE,
                cost_type=TravelRequest.CostType.EMBRAPA_COST,
                origin_city='Cruz das Almas', origin_state='BA',
                destination=dest,
                departure_date=date.today() + timedelta(days=10),
                return_date=date.today() + timedelta(days=12),
                objective=DEMO_OBJECTIVE,
                status=TravelRequest.StatusChoices.APPROVED,
                is_example=True,
            )

        agencia, _ = FundingAgency.objects.get_or_create(
            acronym='FAPESB',
            defaults={'name': '[EXEMPLO] Fundação de Amparo à Pesquisa do Estado da Bahia'},
        )
        ResearchProject.objects.get_or_create(
            number='EXEMPLO-FAPESB-2026',
            defaults={
                'name': '[EXEMPLO] Projeto externo de demonstração',
                'responsible': 'Ana Paula Menezes',
                'is_external': True,
                'funding_agency': agencia,
                'start_date': date(2026, 1, 1),
                'end_date': date(2026, 12, 31),
                'is_example': True,
            },
        )
        Sponsor.objects.get_or_create(
            name='[EXEMPLO] Patrocinador Demonstração Ltda',
            defaults={'document': '00000000000191', 'is_example': True},
        )
        garantir_fluxo_padrao()
        self._carga_sdp(profiles, veiculo)

    def _carga_sdp(self, profiles, veiculo):
        objetivos = [
            'Campanha', 'Colheita', 'Comemoração', 'Concurso', 'Condução de veículo',
            'Conferência', 'Congresso', 'Consultoria/assessoria', 'Curso/treinamento/palestra',
            'Dia-de-campo', 'Estágio', 'Exposição', 'Feira', 'Fórum', 'Inauguração',
        ]
        for nome in objetivos:
            TravelObjective.objects.get_or_create(name=nome)
        SdpApprovalRule.objects.get_or_create(
            code='INTERNACIONAL',
            defaults={'name': 'Viagem internacional', 'phase': 'AWAITING_DE_MAPA',
                      'priority': 10, 'when': {'internacional': True},
                      'description': '[EXEMPLO] Regra editável: internacional vai à DE e ao MAPA.'},
        )
        SdpApprovalRule.objects.get_or_create(
            code='VALOR',
            defaults={'name': 'Valor alto', 'phase': 'AWAITING_DE', 'priority': 20,
                      'when': {'valor_min': '8000'},
                      'description': '[EXEMPLO] Acima de R$ 8.000 vai à Diretoria Executiva.'},
        )
        SdpApprovalRule.objects.get_or_create(
            code='ANTECEDENCIA',
            defaults={'name': 'Pouca antecedência', 'phase': 'AWAITING_PRESIDENT', 'priority': 30,
                      'when': {'antecedencia_max_dias': 5},
                      'description': '[EXEMPLO] Menos de 5 dias vai ao Presidente.'},
        )
        tipo, _ = QuotaType.objects.get_or_create(code='EMBRAPA', defaults={'name': 'Cota Embrapa', 'is_example': True})
        UnitQuota.objects.get_or_create(
            unit='CNPMF', quota_type=tipo, fiscal_year=2026,
            defaults={'initial_amount': D('500000.00'), 'is_example': True},
        )
        agencia, _ = TravelAgency.objects.get_or_create(
            name='Ideias Turismo Ltda',
            defaults={'unit': 'CNPMF', 'discount_national': D('3.00'), 'is_example': True,
                      'payment_method': 'PIX', 'pix_key_type': 'CNPJ',
                      'pix_key': '11222333000181', 'pix_holder_name': 'Ideias Turismo Ltda',
                      'pix_holder_document': '11222333000181'},
        )
        from apps.travel_requests.models import TravelRequest
        viagem = TravelRequest.objects.filter(requester=profiles['cassio'], is_example=True).first()
        if viagem and not viagem.beneficiaries.exists():
            from apps.travel_requests.models import TravelBeneficiary
            TravelBeneficiary.objects.create(
                travel_request=viagem, full_name='Cassio Duarte Oliveira',
                beneficiary_type='EMPLOYEE', rate_category='I',
                registration_number='324308', cpf='635.491.585-72',
                position='Analista', bank_info='Banco do Brasil — agência de exemplo',
                payment_method='PIX', pix_key_type='EMAIL', pix_key='cassio.exemplo@embrapa.br',
                pix_holder_name='Cassio Duarte Oliveira', pix_holder_document='39053344705',
                start_date=viagem.departure_date, end_date=viagem.return_date,
                city='Brasília/DF', daily_quantity=D('2.5'), daily_rate=D('160.00'),
                hotel_value=D('480.00'),
            )
        if viagem and not viagem.transport_requests.exists():
            rt = TransportRequest.objects.create(
                number=proximo_numero('RT'), travel_request=viagem, agency=agencia,
                origin_airport='SSA', destination_airport='BSB', flight_date=viagem.departure_date,
                airline='G3', flight_number='1842', estimated_value=D('890.00'),
                status='APPROVED', ticket_status='REGISTERED', ticket_number='127-0000000001',
            )
            fatura = Invoice.objects.create(
                number=proximo_numero('FATURA'), agency=agencia, gross_amount=D('890.00'), status='EDITING',
            )
            fatura.requests.add(rt)
            pedido = CreditRequest.objects.create(
                number=proximo_numero('SC'), invoice=fatura, amount=D('890.00'),
            )
            carta = CreditLetter.objects.create(
                number=proximo_numero('CC'), credit_request=pedido, gross_amount=D('890.00'),
            )
            preencher_carta(carta)
        if veiculo:
            VehicleMaintenance.objects.get_or_create(
                vehicle=veiculo, title='[EXEMPLO] Revisão dos 20.000 km',
                defaults={'due_km': 20000, 'is_example': True},
            )
        # Viagem de outra pessoa, parada na chefia, para a caixa de aprovação.
        from apps.travel_requests.servicos import iniciar_fluxo
        viajante = profiles.get('chefe')
        if viajante and not TravelRequest.objects.filter(objective='[EXEMPLO] Visita técnica em Feira de Santana').exists():
            destino, _ = Destination.objects.get_or_create(city='Feira de Santana', defaults={'state': 'BA'})
            pendente = TravelRequest.objects.create(
                requester=viajante, employee_type='EMPLOYEE', cost_type='EMBRAPA_COST',
                origin_city='Cruz das Almas', origin_state='BA', destination=destino,
                departure_date=date.today() + timedelta(days=18),
                return_date=date.today() + timedelta(days=19),
                objective='[EXEMPLO] Visita técnica em Feira de Santana',
                itinerary='Cruz das Almas — Feira de Santana',
                status='SUBMITTED', is_example=True,
            )
            iniciar_fluxo(pendente)

        self._cenario_apresentacao(profiles, veiculo)

        self.stdout.write(self.style.SUCCESS('Ambiente de demonstração pronto. Logins (senha: sav@2026):'))
        self.stdout.write('  cassio  -> solicitante (portal Minhas Viagens / wizard)')
        self.stdout.write('  chefe   -> supervisor/aprovador')
        self.stdout.write('  sof     -> financeiro (SOF)')
        self.stdout.write('  chadm   -> CHADM (analisa recursos da requisicao de veiculo)')
        self.stdout.write('  sil     -> SLT (caixa de entrada, lanca no SDP, frota/veiculos)')
        self.stdout.write('  ordenador -> ordenador de despesa (autoriza a AV)')
        self.stdout.write(self.style.WARNING(
            'Todos os cadastros deste comando são EXEMPLO (is_example=true ou prefixo [EXEMPLO]).'
        ))

    def _cenario_apresentacao(self, profiles, veiculo):
        """Cerca de 15 viagens, orçamento consumido, PCV, CNH, frota, SEI e conciliação."""
        from apps.accountability.models import AccountabilityReport
        from apps.fleet.models import Driver, VehicleAssignment
        from apps.travel_requests.sdp_models import (
            CreditLetter, PassportRequest, PaymentAuthorizationDoc, PaymentRequestDoc,
            SavedReport, TaxParameter,
        )

        from apps.notifications.servico import garantir_avisos_padrao
        garantir_avisos_padrao()
        hoje = date.today()
        atividades = list(ResearchActivity.objects.order_by('code'))
        linha = BudgetLine.objects.filter(code='EX-10.25.12.002.00.02.008').first()
        if linha:
            linha.amount_consumed = Decimal('5000.00')
            linha.save(update_fields=['amount_consumed', 'updated_at'])
            if linha.activity_id:
                linha.activity.balance = linha.available
                linha.activity.save(update_fields=['balance', 'updated_at'])

        Driver.objects.filter(cnh_number='00123456789').update(
            cnh_expiry=hoje + timedelta(days=18),
        )
        Driver.objects.get_or_create(
            cnh_number='00999888777',
            defaults={
                'name': '[EXEMPLO] Paulo Ribeiro (CNH vencida)',
                'cnh_expiry': hoje - timedelta(days=12),
                'is_example': True,
            },
        )
        TaxParameter.objects.filter(code__in=('IRRF', 'INSS', 'ISS')).delete()
        for carta in CreditLetter.objects.all():
            preencher_carta(carta)

        def destino(cidade, uf='', internacional=False, pais='Brasil'):
            item, _ = Destination.objects.get_or_create(
                city=cidade,
                defaults={'state': uf, 'country': pais, 'is_international': internacional},
            )
            if internacional and not item.is_international:
                item.is_international = True
                item.country = pais
                item.save(update_fields=['is_international', 'country', 'updated_at'])
            return item

        def viagem(objetivo, quem, status, saida, volta, valor, **extra):
            pessoa = profiles[quem]
            item = TravelRequest.objects.filter(objective=objetivo).first()
            campos = dict(
                requester=pessoa, employee_type='EMPLOYEE', cost_type='EMBRAPA_COST',
                origin_city='Cruz das Almas', origin_state='BA',
                departure_date=hoje + timedelta(days=saida),
                return_date=hoje + timedelta(days=volta),
                objective=objetivo, itinerary=extra.get('roteiro') or objetivo.replace('[EXEMPLO] ', ''),
                status=status, is_example=True,
                committed_value=Decimal(valor) if valor else None,
                commitment_number=extra.get('empenho', ''),
                sei_process=extra.get('sei', ''),
                sdp_phase=extra.get('fase', ''),
                research_activity=extra.get('atividade'),
                destination=extra.get('destino'),
                payment_authorization=extra.get('ap', ''),
            )
            if item is None:
                return TravelRequest.objects.create(**campos)
            for chave, valor_campo in campos.items():
                setattr(item, chave, valor_campo)
            item.save()
            return item

        ativ = lambda i: atividades[i] if atividades else None
        brasilia = TravelRequest.objects.filter(
            objective='[EXEMPLO] Reunião técnica em Brasília (viagem de demonstração)',
        ).first()
        if brasilia:
            brasilia.commitment_number = '2026NE000121'
            brasilia.committed_value = Decimal('2100.00')
            brasilia.payment_authorization = '2026AP000045'
            brasilia.sei_process = '21186.001323/2026-15'
            brasilia.sdp_phase = 'APPROVED'
            brasilia.research_activity = ativ(0)
            brasilia.status = 'APPROVED'
            brasilia.save()
            rt = brasilia.transport_requests.first()
            if rt:
                rt.ticket_status = 'CONFIRMED'
                rt.status = 'TICKET_CONFIRMED'
                rt.save(update_fields=['ticket_status', 'status', 'updated_at'])

        planos = [
            ('[EXEMPLO] Rascunho — coleta em Itabuna', 'cassio', 'DRAFT', 20, 22, None, {}),
            ('[EXEMPLO] Congresso de fruticultura em Ilhéus', 'cassio', 'APPROVED', 4, 7, '3200.00', {
                'empenho': '2026NE000188', 'fase': 'APPROVED', 'sei': '21186.001480/2026-91', 'atividade': ativ(1),
                'destino': destino('Ilhéus', 'BA'), 'roteiro': 'Cruz das Almas — Ilhéus',
            }),
            ('[EXEMPLO] Visita ao campo em Valença', 'cassio', 'APPROVED', -20, -16, '960.00', {
                'fase': 'APPROVED', 'atividade': ativ(2), 'destino': destino('Valença', 'BA'),
                'roteiro': 'Cruz das Almas — Valença', 'sei': '21186.001102/2026-40',
            }),
            ('[EXEMPLO] Curso em Salvador com prestação enviada', 'cassio', 'COMPLETED', -30, -26, '1480.00', {
                'fase': 'CLOSED', 'atividade': ativ(3), 'destino': destino('Salvador', 'BA'),
                'roteiro': 'Cruz das Almas — Salvador', 'empenho': '2026NE000090',
            }),
            ('[EXEMPLO] Reunião em Feira de Santana já encerrada', 'cassio', 'COMPLETED', -45, -44, '640.00', {
                'fase': 'CLOSED', 'atividade': ativ(0), 'destino': destino('Feira de Santana', 'BA'),
            }),
            ('[EXEMPLO] Missão internacional em Lisboa', 'cassio', 'UNDER_REVIEW', 25, 30, '6400.00', {
                'fase': 'AWAITING_DE_MAPA', 'sei': '21186.001510/2026-07', 'atividade': ativ(4),
                'destino': destino('Lisboa', '', True, 'Portugal'),
                'roteiro': 'Salvador — Lisboa',
            }),
            ('[EXEMPLO] Oficina de mandioca em Cruz das Almas', 'cassio', 'APPROVED', -3, -1, '480.00', {
                'fase': 'APPROVED', 'atividade': ativ(5), 'destino': destino('Cruz das Almas', 'BA'),
            }),
            ('[EXEMPLO] Bancada em Petrolina', 'cassio', 'APPROVED', 12, 16, '2800.00', {
                'fase': 'AWAITING_DIRECTOR', 'atividade': ativ(1), 'destino': destino('Petrolina', 'PE'),
                'sei': '21186.001201/2026-33',
            }),
            ('[EXEMPLO] Viagem recusada — datas indisponíveis', 'cassio', 'REJECTED', 8, 9, None, {
                'fase': 'NOT_APPROVED', 'destino': destino('Guanambi', 'BA'),
            }),
            ('[EXEMPLO] Cancelada pelo solicitante — congresso adiado', 'cassio', 'CANCELLED_REQUESTER', 15, 17, None, {
                'fase': 'CANCELLED', 'destino': destino('Recife', 'PE'),
            }),
            ('[EXEMPLO] Complemento de diárias em Brasília', 'sof', 'APPROVED', -8, -6, '800.00', {
                'fase': 'APPROVED', 'atividade': ativ(0), 'destino': destino('Brasília', 'DF'),
                'empenho': '2026NE000200',
            }),
            ('[EXEMPLO] Apoio a dia de campo em Conceição do Almeida', 'sil', 'SUBMITTED', 6, 6, '160.00', {
                'fase': 'AWAITING_APPROVAL', 'atividade': ativ(6) if len(atividades) > 6 else ativ(0),
                'destino': destino('Conceição do Almeida', 'BA'),
            }),
            ('[EXEMPLO] Em análise no SLT — processo de Jequié', 'cassio', 'UNDER_REVIEW', 9, 11, '1100.00', {
                'fase': 'AWAITING_DOCUMENT', 'sei': '21186.001455/2026-62', 'atividade': ativ(2),
                'destino': destino('Jequié', 'BA'),
            }),
        ]
        criadas = []
        for objetivo, quem, status, saida, volta, valor, extra in planos:
            if quem not in profiles:
                continue
            criadas.append(viagem(objetivo, quem, status, saida, volta, valor, **extra))

        por_objetivo = {v.objective: v for v in criadas}
        def pcv(objetivo, status, adiantamento, numero=''):
            item = por_objetivo.get(objetivo)
            if item is None:
                return
            relatorio, _ = AccountabilityReport.objects.get_or_create(
                travel_request=item,
                defaults={'submitted_by': item.requester, 'status': status},
            )
            relatorio.status = status
            relatorio.advance_received = Decimal(adiantamento)
            relatorio.report_number = numero
            relatorio.report_delivered = bool(numero)
            relatorio.sdp_phase = 'CLOSED_REFUND' if status == 'CLOSED' else 'AWAITING_ATTEST'
            relatorio.save()

        pcv('[EXEMPLO] Visita ao campo em Valença', 'DRAFT', '960.00')
        pcv('[EXEMPLO] Curso em Salvador com prestação enviada', 'SUBMITTED', '1480.00', 'RTV-2026-014')
        pcv('[EXEMPLO] Reunião em Feira de Santana já encerrada', 'CLOSED', '800.00', 'RTV-2026-003')

        frota = por_objetivo.get('[EXEMPLO] Congresso de fruticultura em Ilhéus')
        motorista = Driver.objects.filter(cnh_number='00123456789').first()
        if veiculo and frota and not VehicleAssignment.objects.filter(travel_request=frota).exists():
            VehicleAssignment.objects.create(
                travel_request=frota, vehicle=veiculo, driver=motorista,
                notes='[EXEMPLO] Agenda ocupada',
            )
        segunda = por_objetivo.get('[EXEMPLO] Bancada em Petrolina')
        if veiculo and segunda and not VehicleAssignment.objects.filter(travel_request=segunda).exists():
            VehicleAssignment.objects.create(
                travel_request=segunda, vehicle=veiculo, notes='[EXEMPLO] Segundo período',
            )

        lisboa = por_objetivo.get('[EXEMPLO] Missão internacional em Lisboa')
        if lisboa:
            PassportRequest.objects.get_or_create(
                travel_request=lisboa, holder_name='Cassio Duarte Oliveira',
                defaults={'destination_country': 'Portugal', 'status': 'REQUESTED', 'is_example': True},
            )
        if brasilia and not PaymentRequestDoc.objects.filter(status='SUSPENDED').exists():
            aut = PaymentAuthorizationDoc.objects.create(
                number=proximo_numero('AUTPAG'), amount=Decimal('400.00'), authorized=True,
                payment_method='PIX', pix_key_type='EMAIL', pix_key='cassio.exemplo@embrapa.br',
                pix_holder_name='Cassio Duarte Oliveira', pix_holder_document='39053344705',
                travel_request=brasilia,
            )
            PaymentRequestDoc.objects.create(
                payment_authorization=aut, amount=Decimal('400.00'), status='SUSPENDED',
            )
        SavedReport.objects.get_or_create(
            name='[EXEMPLO] Diárias por favorecido',
            defaults={'context': 'SV', 'definition': {'metrica': 'diarias_por_empregado'}, 'is_example': True},
        )
        SavedReport.objects.get_or_create(
            name='[EXEMPLO] Abastecimento por prestação',
            defaults={'context': 'PCV', 'definition': {'metrica': 'abastecimento_por_pcv'}, 'is_example': True},
        )
        _grupo_exemplo(profiles, atividades)

        from apps.notifications.models import AvisoEmail, EnvioEmail
        cobranca = AvisoEmail.objects.filter(code='pcv_vencida').first()
        valenca = TravelRequest.objects.filter(objective='[EXEMPLO] Visita ao campo em Valença').first()
        if cobranca and valenca:
            EnvioEmail.objects.get_or_create(
                chave=f'exemplo|pcv-vencida|{valenca.id}',
                defaults={
                    'notice': cobranca, 'travel_request': valenca,
                    'recipient': 'cassio@embrapa.br',
                    'subject': f'[SAGU] Prazo vencido — viagem {valenca.request_number}',
                    'body': 'Exemplo de cobrança da prestação de contas.',
                    'status': 'ENVIADO', 'reference': 'Exemplo',
                },
            )
